"""Evaluate stored VP on input restoration. Use the 72 existing resistance cases."""
from boundary import G,E,WHOLE,rows,get
from hashlib import sha256
import json,sys
import numpy as np
from restart import Switch,Frame,Outputs
from exercise import clean,later
from copy import copy


def grid():
    active=clean()['enabled']
    cases=rows(G/'reclose.csv')
    assert len(cases)==72
    for p in cases:
        delta=float(p['delta_V'])
        # Trip a previously enabled controller. On a return while charged, try
        # both the old high command and a reset. Neither should start the driver.
        g,d=active
        q=copy(g)
        dead=later(d,power_ok=False)
        assert q.read(dead)==Outputs()
        for n,(arm,rst) in enumerate(((True,False),(False,False),(False,True),(True,False))):
            m=Frame(2000000+1000*n,800+n,raw=0.,vp=15.-delta,reset=rst,arm=arm)
            assert q.read(m)==Outputs()
        for inhibited in (False,True):
            yield dict(inhibited=inhibited,cap_uF=int(p['cap_uF']),delta_V=delta,
                ohm=float(p['loop_ohm']),old_initial_A=float(p['initial_A']))


def source(c):
    h=int(not c['inhibited'])
    # Only an open U5 path gets credit. Do not infer open state from a request.
    return f"""Return after an acknowledged loss. VP retains charge.
Vrail raw 0 15
Vgrant gate 0 PWL(0 0 20u 0 20.01u {h})
Rline raw input {c['ohm']}
Sforward input VP gate 0 package
.model package sw(Ron=1u Roff=1e11 Vt=.5 Vh=.01)
Cstore VP 0 {c['cap_uF']}u ic={15.-c['delta_V']}
.options reltol=.00001 abstol=.001n method=gear
.end
"""


def simulate(p):
    sys.path.insert(0,str(WHOLE/'tools'))
    try:import spice_runtime as sp
    finally:sys.path.pop(0)
    net=source(p)
    sp.logs.clear()
    sp.load(net)
    sp.cmd('save i(vrail) v(vp) v(gate)')
    sp.cmd('tran .04u 120u 0 .04u uic')
    t=np.array(sp.vector('time'))*1e6
    assert abs(t[-1]-120)<1.e-5 and np.max(np.diff(t))<.04001
    i=-np.array(sp.vector('i(vrail)'))
    out=dict(net=sha256(net.encode()).hexdigest(),points=len(t),
        peak_A=float(np.max(i)),end_V=sp.vector('v(vp)')[-1])
    sp.cmd('destroy all')
    sp.cmd('remcirc')
    return out


def validate(r):
    cases=list(grid())
    assert len(r)==len(cases)==144
    peaks=[]
    for p,record in zip(cases,r):
        assert record['net']==sha256(source(p).encode()).hexdigest()
        assert record['points']>=3000
        v=15.-p['delta_V']
        if p['inhibited']:
            assert abs(record['peak_A'])<1e-7 and abs(record['end_V']-v)<2e-6
        else:
            amp=p['delta_V']/p['ohm']
            assert abs(amp-p['old_initial_A'])<1.e-6
            assert abs(record['peak_A']/amp-1)<.002
            peaks.append(record['peak_A'])
            assert record['end_V']>v
    return dict(held=72,unprotected=72,unprotected_over_bound=sum(a>.098600421 for a in peaks),
       min_A=min(peaks),max_A=max(peaks),fast_return_verified=False)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--run'])
    f=E/'recovery.json'
    if '--run' in sys.argv:
        data=[simulate(d)for d in grid()]
        validate(data)
        f.write_text(json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+'\n')
    print(validate(get(f)))
