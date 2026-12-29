"""Follow both steering currents to the common monitor and preserve one cycle for display."""
import numpy as np

from pulse_heat import signals, powers


def charges(x,i):
    """Split positive and negative charge at interpolated zero crossings."""
    a,b=i[:-1],i[1:]
    crossing=(a>0)!=(b>0)
    areas=(np.maximum(0.,a)+np.maximum(0.,b))*np.diff(x)/2
    areas[crossing]*=np.maximum(a[crossing],b[crossing])/np.abs(a[crossing]-b[crossing])
    forward=float(np.sum(areas))
    net=float(np.trapezoid(i,x))
    return dict(positive_C=forward,negative_C=net-forward,net_C=net)


def monitor(trace):
    t=trace['time']
    checks=[]
    for stop in (.8,.9):
        start=stop-.1
        x=np.r_[start,t[(start<t)&(t<stop)],stop]
        mean=lambda y:float(np.trapezoid(y,x)/.1)
        m=np.interp(x,t,trace['v(screen_mon)'])
        assert min(m)>1.33
        load=m/4.0249e6+2*(m-1.65)/12.02e6+100e-6
        charge=330e-9*float(m[-1]-m[0])
        rows={}
        total=np.zeros_like(x)
        for name,k in (('V5','a'),('V6','b')):
            e=signals(trace,k,x)
            anode=e.s+e.k
            diode=anode-m
            current=e.steer
            total+=current
            # Both terms in this split use signed current from the same time step.
            steering=mean(e.s*current)
            dissipated=mean(diode*current)
            transferred=mean((m-e.k)*current)
            assert abs(steering-dissipated-transferred)<1e-10
            rows[name]=dict(monitor_term_W=steering,dissipated_W=dissipated,
                     remaining_W=transferred,charge=charges(x,current),mean_A=mean(current),
                     reverse_peak_V=float(-min(diode)),forward_peak_V=float(max(diode)),
                     min_A=float(min(current)),max_A=float(max(current)))
        mismatch=mean(total-load)-charge/.1
        assert abs(mismatch)<1e-6
        checks.append(dict(legs=rows,end_s=stop,mean_load_A=mean(load),
             monitor_min_V=float(min(m)),monitor_max_V=float(max(m)),
             net_cap_C=charge,charge_balance_A=mismatch))
    return checks


def cycle(trace,model):
    """Interpolate sampled powers for a chart only. No averaging uses this smaller grid."""
    t=trace['time']
    x=np.linspace(.815,.816,251)
    start,stop=np.searchsorted(t,x[[0,-1]])
    out=dict(start_s=float(x[0]),end_s=float(x[-1]),step_us=4,source_points=int(stop-start))
    for name,k in (('V5','a'),('V6','b')):
        w=powers(signals(trace,k),model.currents)
        out[name]={field:np.round(np.interp(x,t,w[field]),3).tolist()
                   for field in ('screen_W','plate_W')}
    return out
