"""Compare U5 ramp options against the same charge and readiness conditions."""
from itertools import product
from charge import after,WAIT,rising
from boundary import COLD,rows
from startup_trace import evaluate


CANDIDATES=[(220,2,1.1),(82,4,1.3),(68,4,1.3),(56,5,1.3),(47,6,1.3),(27,10,1.3)]
TRIAL=(27,10,1.3)


def regression(state):
    limit=state['base']['current_limit_mA']
    trial=[]
    for nF,count,upper in CANDIDATES:
        row=evaluate(state,nF,count,upper)
        if (nF,count,upper)==TRIAL:
            cases=row['cases']
        row.pop('cases')
        opened=2 if (nF,count,upper)==TRIAL else 1
        row['open_limit']=opened
        row['minimum_nF']=.5*nF*(count-opened)
        row['maximum_nF']=upper*nF*count
        row['current_mA']=after(15.75,(count-opened)*nF/220,WAIT)
        row['spare_mA']=limit-row['current_mA']
        assert row['spare_mA']>0
        assert row['timed_out']==(4 if nF in (82,220) else 0)
        assert row['started']+row['timed_out']==64*(opened+1)
        trial.append(row)
    return trial,cases


def supply(state):
    nF,count,upper=TRIAL
    lim=state['base']['current_limit_mA']
    # Preserve all unique old settings. Map a lost capacitor to one open here.
    prior={(float(k['J2_V']),float(k['rise_ms']),int(k['copies']),
       float(k['retained']),float(k['IdVdt_uA']))for k in rows(COLD) if float(k['rise_ms'])>=1}
    assert len(prior)==640
    first,second=[],[]
    for v,ms,n,f,i in sorted(prior):
        first.append(rising(v,ms))
        second.append(after(v,(count-2+n)*nF/220,WAIT,f,i))
    extra=[after(v,8*nF/220,WAIT,f,i) for v,ms,n,f,i in sorted(prior) if n==1]
    assert len(extra)==320
    fast=[]
    for v,ms,rate,n in product((14.5,15.,15.4,15.75),(.001,.01,.1,1.,10.,100.),(2.,4.6,8.,12.,14.),(8,9,10)):
        fast.append(max(rising(v,v/rate),after(v,n*nF/220,WAIT)))
    peak=max(first+second+extra+fast)
    min_cap=.5*nF*(count-2)
    assert peak<lim and len(fast)==360
    assert 500e-6<(4.5-1.8)*min_cap*1e-9/3.66e-6
    assert min_cap==108
    return dict(unique=len(first)+len(extra),fast=len(fast),peak_mA=peak,margin_mA=lim-peak,
            upper_nF=nF*count*upper,minimum_nF=min_cap,
            bypass_uA=130*3.66/min_cap,
            cold_guard_ms=(4.5-1.8)*min_cap/3.66,
            open_count=2,prior_two_open_mA=after(15.75,3*56/220,WAIT),
            three_open_mA=after(15.75,7*nF/220,WAIT))
