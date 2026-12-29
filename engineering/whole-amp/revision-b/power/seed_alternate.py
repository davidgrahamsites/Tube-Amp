"""Exercise an initial -30 V holding capacitor on the reduced quiet fixture.

An earlier full audio fixture could not initialize the 198 V case with both
nodes set to -30 V. Validate this fixture against solved reference cases and
keep the full case separate. Use no forced-open delay reduction.
"""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json
import re
import sys
import opening as op
from opening import bias


def run(folder,line,impose=True,step=35e-6):
    case=dict(line=line,seed=-30.,fault='C28 short',step=step,uF=8.)
    source=bias.protected((folder/f'basis-{line}.cir').read_text(),case['uF'])
    d=op.idle_only(source)
    for key in ['hold_cap']+(['bias_grid'] if impose else []):
        d,n=re.subn(r' v\('+key+r'\)=\S+',' v('+key+')=-30.0',d)
        assert n==1
    ic=float(re.search(r' v\(bias_grid\)=(\S+)',d)[1])
    info=dict(case=case,source=bias.fixture_hash(source),deck=bias.fixture_hash(d),
        include_audio=False,grid_IC_V=ic,hold_IC_V=-30.,edge_us=1.,open_us=10.,
        code=[sha256(Path(p).read_bytes()).hexdigest() for p in (__file__,op.__file__,bias.__file__,op.transition.__file__)])
    key=sha256(json.dumps(info).encode()).hexdigest()[:16]
    path=folder/f'reducedseed-{line}-{key}.json'
    if path.exists():
        v=json.loads(path.read_text())
        assert v['key']==info
        return v
    print('start',info['case'],ic,flush=True)
    with patch.object(bias,'fault_deck',lambda d,f,c:op.primary(d,f,c,1.,10.)):
        trip=bias.detect(d,case['fault'],step)
        assert all(trip['commands_s'].values())
        print('detected',line,trip['commands_s'],flush=True)
        z=bias.stress(case,d,max(trip['commands_s'].values()))
    result=dict(key=info,trip=trip,observed=z)
    path.write_text(json.dumps(result,allow_nan=False)+'\n')
    print('done',line,z['prior_reserve_V'],max(t['plate_W']['mean100_max_after'] for t in z['tubes'].values()),flush=True)
    return result


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for a in sys.argv[2:]:
        v=float(a) if '.' in a else int(a)
        run(folder,abs(v),v>0)
