"""Check the change to the run range under the original full mains fixture."""
from cold import run
from circuit import E,a,insert
import json,sys
import cold
from steady import stage
from unittest.mock import patch

def gated(source,p,boot=False):
    out=insert(source,p,boot)
    if not boot:return out
    # Same threshold circuits as run_range, held out until both clocks qualify.
    out=stage(out,.64)
    out=a.swap(out,'Vedgeguard limit 0 0.33','Vedgeguard limit 0 PWL(0 .33 9 .33 9.000001 .16)')
    out=a.swap(out,'Vsteady runlimit 0 0.64','Vsteady runlimit 0 PWL(0 2 9 2 9.000001 .64)')
    return a.swap(out,'.end',"""Bsmall small 0 V=min(abs(V(delta))-.025,.14-V(lag))
Ssmall triphi tripedge small enabled OVSW
Einvert fall 0 delta 0 -1
Vfalllevel fallref 0 PWL(0 2 9 2 9.000001 .1)
Venable enabled 0 PWL(0 2 9 2 9.000001 0)
Sfall triphi tripedge fall fallref OVSW
.end""")
if __name__=='__main__':
    v,ohm,m=map(int,sys.argv[1:4])
    config=dict(hot=True,edge=.33,tau=23,method=m)
    with patch.object(cold,'insert',gated):result=run(v,ohm,config)
    print('at 9 s',result['run_sense'],'final',result['pre_end_V'],result['third_held_V'])
    target=E/f'transfer-{v}-{ohm}.json'
    if '--save' in sys.argv:target.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert result==json.loads(target.read_text())
