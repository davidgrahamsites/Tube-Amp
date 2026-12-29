"""Check the most severe high-line trajectory with independent integration."""
from board import E, check
from trial import stress
from solve import solve
from metrics import measure
import json


def crosscheck():
    d,hz=stress(132,False)
    assert d.count('method=gear')==1
    return d.replace('method=gear','method=trap'),hz


if __name__=='__main__':
    check()
    row,t,y=solve(132,.00005,crosscheck(),stop=9.7)
    measure(row,t,y)
    row.pop('rearm_ohm_J',None)
    row.update(hv_turns_factor=1.02,reset_trial=False)
    print(row['full'],row['C29'],row['C30'],flush=True)
    (E/'trap.json').write_text(json.dumps(row,indent=2,allow_nan=False)+'\n')
