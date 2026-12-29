"""A dark-tube monitor charge comparison. Integrate the two leak regions exactly."""
from itertools import product
from math import expm1, log
import numpy as np


def exposure(source, resistor, capacitance, feeds, diode, target_drop):
    """Solve until the feed drop falls to target_drop. Also integrate by quadrature."""
    assert feeds in (1,2)
    initial = source-diode
    stop = initial-target_drop
    # The off-state SCR leak is 100 uA per V up to 1 V behind 3300 ohms.
    knee = 1.+3300*100e-6
    assert stop>knee>0
    g = 1/4.0249e6+2/12.02e6
    pedestal = 2*1.65/12.02e6
    t = energy = 0.
    # KCL in the voltage domain. Current into the monitor capacitor is affine per region.
    for start, end, load, offset in ((0.,knee,g+1/13300,-pedestal),
                                    (knee,stop,g,100e-6-pedestal)):
        conductance = feeds/resistor+load
        final = (initial*feeds/resistor-offset)/conductance
        tau = capacitance/conductance
        assert final>end
        dt = tau*log((final-start)/(final-end))
        a,b = initial-final, final-start
        t += dt
        energy += (a*a*dt - 2*a*b*tau*expm1(-dt/tau)
                  - .5*b*b*tau*expm1(-2*dt/tau))/resistor
    # Separate check. Integrate dt/dV and power times dt/dV without using tau or final.
    z, weights = np.polynomial.legendre.leggauss(16)
    t_check = e_check = 0.
    for lo, hi in ((0.,knee),(knee,stop)):
        m = lo + (z+1)*(hi-lo)/2
        feed = (source-diode-m)/resistor
        net = feeds*feed - m/4.0249e6 - 2*(m-1.65)/12.02e6 - np.minimum(100e-6,m/13300)
        assert np.min(net)>0
        increments = .5*(hi-lo)*capacitance*weights/net
        t_check += float(np.sum(increments))
        e_check += float(np.sum(increments*feed**2*resistor))
    assert abs(t_check-t)<1e-12 and abs(e_check-energy)<1e-11
    assert abs(final*conductance-(initial*feeds/resistor-offset)) < 1e-12
    return dict(source_V=source,feed_ohm=resistor,monitor_F=capacitance,conducting=feeds,
                steer_V=diode,initial_feed_A=initial/resistor,initial_drop_V=initial,
                final_monitor_if_no_trip_V=final,monitor_at_crossing_V=stop,
                seconds_to_saved_peak=t,feed_J_to_saved_peak=energy,
                short_J_same_time=t*source**2/resistor,
                time_check_s=abs(t_check-t),heat_check_J=abs(e_check-energy))


def envelope(target, high_trip):
    errors = (0.,1.7)
    cases = [exposure(*p,target) for p in product((374.44,515.),(1656,1726,1874,1944),
                                     (297e-9,330e-9,363e-9),(1,2),errors)]
    # The high trip would invalidate an uninterrupted charge trajectory above its limit.
    assert max(r['monitor_at_crossing_V'] for r in cases)<high_trip
    nominal = [r for r in cases if r['source_V']==374.44 and r['feed_ohm']==1874
               and r['monitor_F']==330e-9 and r['steer_V']==0.]
    assert len(nominal)==2
    return dict(cases=len(cases),scope='Dark tube. Step source. Equal active feeds. 363 nF is a trial high value.',
         crossing_drop_V=target,reference=nominal,
         max_seconds=max(cases,key=lambda r:r['seconds_to_saved_peak']),
         max_energy=max(cases,key=lambda r:r['feed_J_to_saved_peak']),
         verification=dict(error_s=max(r['time_check_s'] for r in cases),
                           error_J=max(r['heat_check_J'] for r in cases)))
