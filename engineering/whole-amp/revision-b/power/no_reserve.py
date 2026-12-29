"""Keep the no-reserve failure as a control. Compare overlapping solved windows before dropout."""
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
import sys
import json
import opening as op
from opening import bias


def run(folder,step,end,rel):
    case=dict(list(bias.cases())[13],step=step,end=end)
    d=op.idle_only(bias.protected((folder/'basis-235.4.cir').read_text(),0.))
    if rel!=.0005:d=d.replace('.end\n',f'.options reltol={rel}\n.end\n')
    # Remove the added reserve. Keep the stock capacitances. Keep the same switch and deadline.
    key=sha256((bias.fixture_hash(d)+str(case)+str(rel)).encode())
    for p in (__file__,op.__file__,op.transition.__file__,bias.__file__):
        key.update(Path(p).read_bytes())
    path=folder/f'nohold-{key.hexdigest()[:16]}.json'
    if path.exists():
        q=json.loads(path.read_text())
        assert q['key']==key.hexdigest()
        return q
    print('start',step,end,rel,flush=True)
    with patch.object(bias,'fault_deck',lambda d,f,c:op.primary(d,f,c,1.,10.)):
        trip=bias.detect(d,case['fault'],step)
        assert all(trip['commands_s'].values())
        z=bias.stress(case,d,max(trip['commands_s'].values()))
    item=dict(key=key.hexdigest(),case=case,relative_tolerance=rel,trip=trip,observed=z)
    print('no reserve',step,end,z['grid_at_open_V'],max(v['plate_W']['mean100_max_after'] for v in z['tubes'].values()),flush=True)
    path.write_text(json.dumps(item,allow_nan=False)+'\n')
    return item


if __name__=='__main__':
    v=Path(sys.argv[1])
    for dur,rel in [(.92,.0005),(1.8,.001)]:
        for dt in (35.e-6,17.5e-6):run(v,dt,dur,rel)
