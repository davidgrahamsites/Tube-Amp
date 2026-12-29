"""Bound two loaded voltage channels without taking credit for common errors."""
from test_port import indicated_peak
from relay_load import budget
from proof_bounds import scores,current

def compare(ma):
    # The largest current drawn at the test terminals is not the entire supply
    # budget. Use the permitted source error plus a separate 100 uA load.
    lo=(.98*ma-.10)*.001
    hi=(1.02*ma+.10)*.001
    v=lo/(1/(4*340*.99)+2/598896.5+1/6e6)
    # No credit for the parallel paths on the shorted part.
    f=hi*(3*340*1.01+.5)
    a=indicated_peak(v,1.)[0]
    b=indicated_peak(f,1.)[1]
    threshold=(a+b)/2
    maximum=min(a-1.05*threshold,.95*threshold-b)
    return dict(mA=ma,V_low=v,short_high=f,good_lower=a,short_upper=b,
                center_V=threshold,headroom_V=maximum,spare_V=maximum-.12)

def limits():
    trials=[compare(n)for n in (12,16,18,20,22,24,26)]
    assert [q['spare_V']>0 for q in trials]==[False]*4+[True]*3
    fixed=[]
    for ma in (12,24):
        z=compare(ma)
        upper=(ma*1.02+.1)*.001*4*340*1.01
        ok=scores((z['V_low'],upper),ma,1.,.12,28.31)
        fault=scores((0.,z['short_high']),ma,1.,.12,28.31)
        seen=current((ma*.98,ma*1.02),ma)
        assert ok['margin']>0 and seen['margin']>0
        assert (fault['possible_margin']<0)==(ma==24)
        fixed.append(dict(mA=ma,upper_V=upper,normal=ok,short=fault,readback=seen))
    return dict(sweep=trials,fixed=fixed,min_output_rail_headroom_V=44-1-fixed[-1]['upper_V'],
                candidate_cutoff_V=28.31,extra_V=.12)

def supply():
    base=budget()
    # Spend the full 48 V source allowance even if the resistor drop is lower.
    # Add a separate 20 mA load for readout and logic on top of the prior pilot.
    pcs=48*.024*1.02/.70
    states=[]
    for state in base['states']:
        v=state['V']
        p=state['total_W']+pcs+.020*v
        states.append(dict(rail_V=v,prior_W=state['total_W'],read_W=.02*v,total_W=p,
                           total_A=p/v,spare_W=30.72-p,spare_A=1.28-p/v))
    w=min(s['spare_W']for s in states)
    i=min(s['spare_A']for s in states)
    assert len(states)==6 and w>0 and i>0
    return dict(test_W=pcs,states=states,min_spare_W=w,min_spare_A=i,
                efficiency_assumed=.7,actual_load_verified=False)
