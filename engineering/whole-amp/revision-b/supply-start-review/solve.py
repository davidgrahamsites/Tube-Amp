"""Execute one transient. Read each saved trace once and keep compact statistics."""
from hashlib import sha256
import numpy as np
from supply import STOP, LOSS, OFF, RETURN, BLOCK, RETRY, build, m
from board import E
import json

NODES='main screen pre early screenreg screenmon htct bias_raw bias_filter bias_store raw5 port cup centre clo charge can29 can30 hv_a hv_b line feed_ac heater'.split()
BRANCHES='vcan29 vcan30 va vb vt vsense5 vguard'.split()
PROBES={k:f'v({k})' for k in NODES}|{k:f'i({k})' for k in BRANCHES}
def solve(v,step,source=None,stop=STOP):
    sp=m.sp
    d,hz=source or build(v)
    sp.logs.clear()
    sp.cmd('version')
    version=[s for s in sp.logs if 'ngspice-' in s.lower()]
    sp.load(d)
    sp.cmd('save '+' '.join(PROBES.values()))
    sp.cmd(f'tran {step} {stop} 0 {step} uic')
    t=np.array(sp.vector('time'))
    assert t[-1]>=stop-1e-8 and np.all(np.diff(t)>0), (t[-1],sp.logs[-8:])
    vec={k:np.array(sp.vector(name)) for k,name in PROBES.items()}
    sp.cmd('destroy all')
    assert all(len(x)==len(t) and np.all(np.isfinite(x)) for x in vec.values())
    return {'line_V':v,'Hz':hz,'max_step_s':step,'samples':len(t),'end_s':float(t[-1]),
            'version':version,'netlist_sha256':sha256(d.encode()).hexdigest()},t,vec

if __name__=='__main__':
    from board import check
    check()
    for v,dt in [(132,.0001),(242,.0001),(235.4,.0001),(132,.00005)]:
        print('Starting',v,dt,flush=True)
        row,t,y=solve(v,dt)
        from metrics import measure
        measure(row,t,y)
        print(row['samples'],row['line_V'],row['full'],flush=True)
        p=E/f'{v}-{round(dt*1e6)}.json'
        p.write_text(json.dumps(row,indent=2,allow_nan=False)+'\n')
