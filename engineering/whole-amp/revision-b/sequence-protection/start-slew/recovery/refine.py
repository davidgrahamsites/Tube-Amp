"""Isolate tolerance changes at the fastest switch corner before repeating control comparisons."""
import replay
from unittest.mock import patch
import sys,json
BASE=replay.transform
def set_error(job,rt,at,vt):
    before,after=BASE(job)
    keys='reltol=2e-4 abstol=1e-9 vntol=1e-6'
    assert after.count(keys)==1
    return before,after.replace(keys,f'reltol={rt} abstol={at} vntol={vt}')
def run(i,dt,values):
    job=dict(id=f'probe-{i}-{dt:g}',index=i,case=replay.ROWS[i]['case'],step=dt*1e-6)
    with patch.object(replay,'transform',lambda j:set_error(j,*values)):
        r=replay.calculate(job)
        return dict(tolerance=values,**r)
if __name__=='__main__':
    lane=int(sys.argv[1])
    probes=[('1e-6','1e-9','1e-6'),('1e-5','1e-9','1e-6'),('5e-5','1e-9','1e-6'),('1e-5','1e-10','1e-7')]
    rows=[run(60,1.,values) for values in probes[lane::2]]
    (replay.E/f'probe-{lane}.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
