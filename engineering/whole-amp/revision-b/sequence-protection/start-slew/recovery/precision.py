"""Use tighter tolerances to quantify the behavioral source law independently."""
from unittest.mock import patch
import json,sys
import replay

def settings(job):
    b,after=replay.transform(job)
    keys='reltol=2e-4 abstol=1e-9 vntol=1e-6'
    assert after.count(keys)==1
    return b,after.replace(keys,'reltol=1e-6 abstol=1e-11 vntol=1e-9')

def specs():
    for i in (60,61,62,42,48,46,52):
        for dt in (1.,.25):
            yield dict(id=f'precision-{i}-{dt:g}',index=i,case=replay.ROWS[i]['case'],step=dt*1e-6)

if __name__=='__main__':
    lane=int(sys.argv[1])
    assert lane in (0,1)
    route=replay.transform
    def tight(job):
        with patch.object(replay,'transform',route):
            return settings(job)
    with patch.object(replay,'transform',tight):
        rows=[replay.calculate(j)for j in list(specs())[lane::2]]
    (replay.E/f'precision-{lane}.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
