"""Postprocess the two 1 ohm cathode shunts and socket stoppers on the same transient."""
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
LIMITS=ROOT.parent/'simulation/fast-cathode-trip.json'


def trial():
    q=json.loads(LIMITS.read_text())
    low,high=q['equivalent_threshold_A']
    times=sorted({v['tau_s'] for v in q['rows']})
    assert len(times)==2 and .01960<times[0]<.01961 and .02444<times[1]<.02445
    assert .12936<low<.12937 and .14251<high<.14252
    return low,high,times


def response(t,x,tau,initial):
    """Exact end samples for linear interpolation and an upper comparison within each step."""
    u=np.diff(t)/tau
    assert np.all(u>0)
    a=-np.expm1(-u)
    b=1-a/u
    tiny=u<1.e-4
    z=u[tiny]
    b[tiny]=z*(.5-z*(1/6-z/24))
    moves=a*x[:-1]+b*np.diff(x)
    y=np.empty(len(t))
    y[0]=initial
    value=initial
    for i,(change,delta) in enumerate(zip(a,moves,strict=True),1):
        value+=delta-change*value
        y[i]=value
    peak=y[:-1]+a*np.maximum(0.,np.maximum(x[:-1],x[1:])-y[:-1])
    assert max(peak)+1.e-10>=max(y)
    return y,peak


def self_test():
    t=np.r_[0.,np.geomspace(1.e-12,.3,5000)]
    for tau in trial()[2]:
        for initial in (0.,.125):
            for slope in (-.25,0.,1.5):
                x=.08+t*slope
                y,peak=response(t,x,tau,initial)
                exact=.08+np.exp(-t/tau)*(initial-.08)+slope*(t-tau+tau*np.exp(-t/tau))
                assert max(abs(y-exact))<2.e-12
                assert max(peak)+1.e-10>=max(exact)
    assert len(trial()[2])==2


def one(t,current,drop,shunt,grid):
    low,high,times=trial()
    data=[]
    assert t[0]>=0 and t[0]<1.e-6 and t[-1]>=.7-1.e-9
    # Assume the first observed value also holds over the initial sub-microsecond gap.
    if t[0]>0:
        t=np.r_[0.,t]
        current=np.r_[current[0],current]
        drop=np.r_[drop[0],drop]
    assert np.all(np.isfinite(current)) and np.all(np.isfinite(drop))
    for tau in times:
        y,upper=response(t,current,tau,0.)
        earlier,pre=response(t,current,tau,.125)
        assert min(earlier-y)>-1.e-11
        # Each shunt feeds a noninvasive equivalent-current observer. No clamp model is implied.
        k=int(np.argmax(y))
        data.append(dict(tau_s=tau,peak_A=float(y[k]),peak_s=float(t[k]),upper_A=float(max(upper)),
                 upper_125mA_initial_A=float(max(pre)),peak_after_attack_125mA_initial_A=float(max(pre[t[:-1]>=.1])),
                 earliest_margin_A=float(low-max(pre)),latest_margin_A=float(high-max(pre))))
    heat=[]
    for l in range(7):
        start,stop=l/10,(l+1)/10
        x=np.r_[start,t[(t>start)&(t<stop)],stop]
        sense=np.interp(x,t,current)
        u=np.interp(x,t,drop)
        heat.append(dict(start_s=start,stop_s=stop,sense_average_A=float(np.trapezoid(sense,x)*10),
           shunt_W=float(np.trapezoid(sense*sense,x)*10),grid_stop_W=float(np.trapezoid(u*u,x)/150.),
           stop_peak_V=float(max(abs(u))),peak_abs_shunt_A=float(max(abs(sense)))))
    return dict(shunt=shunt,stopper=grid,RC=data,blocks=heat)


def observe(t,w):
    return {leg:one(t,w['sense_'+leg],w['grid_'+leg+'_feed']-w['el34_g'+leg],shunt,stop)
            for leg,shunt,stop in [('a','R110','R36'),('b','R111','R37')]}


if __name__=='__main__':
    self_test()
    print(trial())
