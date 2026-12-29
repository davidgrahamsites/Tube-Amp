"""Check a synchronized Drive capture. Do not run the source simulator here."""
from math import isclose
import numpy as np


def fraction(y):
    """Fraction of each linearly interpolated interval for which y exceeds zero."""
    a,b = y[:-1],y[1:]
    q = ((a>0) & (b>0)).astype(float)
    cross = (a>0) != (b>0)
    q[cross] = np.maximum(a[cross],b[cross])/np.abs(b[cross]-a[cross])
    return q


def share(y, power, dt):
    """Interpolate power and the threshold crossing within each adaptive step."""
    q = fraction(y)
    inside = np.where(y[:-1]>0, power[:-1], power[1:])
    outside = power[:-1]+power[1:]-inside
    heat = np.sum(dt*q*(inside+.5*q*(outside-inside)))
    return float(heat/np.sum(dt*.5*(power[:-1]+power[1:])))


def frozen_screen(a, s, g, diode, currents, avg):
    """Change the screen feed alone. Freeze the other electrodes and steering current."""
    # Preserve the solver residual by anchoring each source sample to the recorded run.
    old = currents(a,s,g)[1]
    source = s + 1874*(old+diode)
    rows = []
    for r in (1656,1726,1800,1874,1944):
        y = s.copy()
        for _ in range(5):
            i2 = currents(a,y,g)[1]
            # The current law varies as max(0, y/9.3 + .95*g)^1.5 at fixed a.
            slope = 1.5*i2/np.maximum(1e-12, y + 9.3*.95*g)
            y -= (y + r*(diode+i2)-source)/(1.+r*slope)
        i2 = currents(a,y,g)[1]
        error = float(np.max(np.abs(y+r*(diode+i2)-source)))
        assert error < 1e-7 and np.min(y) > 0
        rows.append(dict(ohm=r, screen_W=avg(y*i2), feed_W=avg((i2+diode)**2)*r,
                         residual_V=error))
    assert abs(rows[3]['screen_W']-avg(s*old)) < 1e-9
    return rows


def observer(t, data, meter):
    low, high, taus = meter.trial()
    rows = []
    # Insert the window edge inside the sampled ramp so its first partial step is included.
    x = np.r_[t[t<.8],.8,t[t>.8]]
    idx = x[:-1] >= .8
    for side in 'ab':
        shunt = np.interp(x,t,data['v(sense_'+side+')'])
        for tau in taus:
            # Start both observers at the capture edge. Carry history across the windows.
            # The upper history is a declared initial condition, not proof of earlier state.
            for initial in (0.,.125, high):
                filtered, upper = meter.response(x, shunt, tau, initial)
                peak = float(max(upper[idx]))
                rows.append(dict(side=side, tau_s=tau, initial_A=initial,
                            peak_last_upper_A=peak, peak_last_samples_A=float(max(filtered[x>=.8])),
                            margin_to_early_A=low-peak))
    return rows


def segment(t, data, cached, currents):
    end = cached['end_s']
    start = end-.1
    x = np.r_[start,t[(t>start)&(t<end)],end]
    assert len(x)==cached['samples'] and min(np.diff(x))>0
    dt = np.diff(x)
    weights = 5*np.r_[dt[0],dt[:-1]+dt[1:],dt[-1]]
    assert abs(np.sum(weights)-1)<1e-9
    def avg(q): return float(np.sum(weights*q))
    def rms(q): return avg(q*q)**.5
    def slope(q): return float(q[-1]-q[0])/.1
    def node(k): return np.interp(x,t,data['v('+k+')'])
    def voltage(y):
        return dict(min_V=float(min(y)),mean_V=avg(y),max_V=float(max(y)),
                    ac_rms_V=rms(y-avg(y)))
    def leg(k):
        number = 'V5' if k=='a' else 'V6'
        prior = cached[number]
        cathode = node('k_'+k)
        sensor = node('sense_'+k)
        a,s,g = [node(n+k)-cathode for n in ('ot_p','el34_s','el34_g')]
        ia,i2,i1 = currents(a,s,g)
        monitor = node('screen_mon')
        diode = np.interp(x,t,data['@dsteer'+k+'[id]'])
        pair = node('grid_'+k+'_feed')
        iin = (node('screen_limited')-node('el34_s'+k))/1874
        iw = (node('p'+k+'_w')-node('ot_p'+k))/90.52235
        igrid = (pair-node('el34_g'+k))/1500
        ilim = np.clip((cathode-sensor)/22.,0.,.125)
        ik = ia+i2+i1
        terminal = avg(s*(iin-diode))
        span = prior['covariance_bound_W']
        delta = terminal-prior['screen_terminal_W']
        assert abs(delta)<=span+1e-10
        assert abs(avg(s*iin)-prior['feed_proxy_W'])<1e-9
        assert abs(avg(a*iw)-prior['plate_terminal_W'])<1e-9
        assert abs(avg(diode*(s+cathode-monitor))-prior['diode_W']) < 1e-9
        assert abs(avg((cathode-sensor)*ilim)-prior['limiter_W'])<1e-8
        # Average displacement currents from the two endpoints, including the plate-grid capacitor.
        residuals = dict(plate=avg(iw-ia)-8.4e-12*slope(a)-1.1e-12*slope(a-g),
             grid=avg(igrid-i1)-15.4e-12*slope(g)-1.1e-12*slope(g-a),
             cathode=avg(sensor-ik)-8.4e-12*slope(a)-15.4e-12*slope(g),
             screen=avg(iin-diode-i2))
        # Charge through the raw shunt includes the 220 uF return and the slow discharge leg.
        balance = avg(sensor-ilim-(cathode-sensor)/100000)-220e-6*slope(cathode-sensor)
        real = avg(a*ia)
        out = dict(plate_conduction_W=real, screen_conduction_W=avg(s*i2),
            plate_pin_minus_conduction_W=avg(a*iw)-real,
            screen_pin_minus_conduction_W=terminal-avg(s*i2),
            screen_terminal_W=terminal, moments_delta_W=delta,
            screen_steering_W=avg(s*diode), grid_conduction_W=avg(g*i1),
            screen_mean_A=avg(i2),screen_peak_A=float(max(i2)),
            screen_peak_W=float(max(s*i2)), plate_peak_W=float(max(a*ia)),
            plate_mean_A=avg(ia),plate_peak_A=float(max(ia)), plate_weighted_V=real/avg(ia),
            grid_mean_A=avg(i1),grid_peak_A=float(max(i1)),grid_charge_C=.1*avg(i1),
            cathode_average_A=avg(ik), cathode_peak_A=float(max(ik)),cathode_rms_A=rms(ik),
            above_150mA_ms=float(1e3*sum(dt*fraction(ik-.15))),
            above_zero_ms=float(1e3*sum(dt*fraction(g))),
            below_minus100_ms=float(1e3*sum(dt*fraction(-100-g))),
            on_limiter_ms=float(1e3*sum(dt*fraction(cathode-sensor-2.75))),
            plate=voltage(a),screen=voltage(s),grid=voltage(g),cathode=voltage(cathode),
            splitter=voltage(node('pi_p1' if k=='a' else 'pi_p2')),
            grid_return=voltage(pair-node('bias_grid')),
            screen_share_below_250V=share(250-a,s*i2,dt),
            screen_share_below_100V=share(100-a,s*i2,dt),
            pin_mean_residual_A=residuals, limiter_balance_A=balance,
            frozen_feed=frozen_screen(a,s,g,diode,currents,avg))
        return out

    v = node('speaker')
    a,b = leg('a'),leg('b')
    # Integrate the square of the linear interpolant, rather than linearly interpolating v^2.
    excess = float(np.sum(dt*np.diff(v)**2)/(.1*6*8))
    ac = avg(v*v)/8 - avg(v)**2/8 - excess
    assert isclose(avg(v*v)/8,cached['total_endpoint_W'],rel_tol=1e-10)
    da = a['plate_mean_A']-b['plate_mean_A']
    dv = a['plate_weighted_V']-b['plate_weighted_V']
    d_current = da*(a['plate_weighted_V']+b['plate_weighted_V'])/2
    d_voltage = dv*(a['plate_mean_A']+b['plate_mean_A'])/2
    d_power = a['plate_conduction_W']-b['plate_conduction_W']
    assert abs(d_power-d_current-d_voltage)<1e-10
    return dict(end_s=end, samples=len(x), load_ac_W=ac, endpoint_excess_W=excess,
            input_bias_V=avg(node('bias_grid')), V5=a,V6=b,plate_difference_W=d_power,
            mean_current_term_W=d_current,weighted_voltage_term_W=d_voltage)


def reduce_capture(data, profile, model, meter):
    t = data['time']
    assert str(data['fixture'])==profile['fixture'] and int(data['steps'])==profile['steps']
    assert len(t)==profile['samples'] and t[0]<.7 and abs(t[-1]-.9)<1e-9
    for k in ['time']+profile['vectors']:
        assert data[k].dtype==np.float64 and np.isfinite(data[k]).all() and data[k].shape==t.shape
    assert min(np.diff(t))>0 and max(np.diff(t))<=.0010001/profile['steps']
    return dict(start_s=float(t[0]),samples=len(t),fixture=profile['fixture'],
                RC=observer(t,data,meter),
                windows=[segment(t,data,r,model.currents) for r in profile['windows']])
