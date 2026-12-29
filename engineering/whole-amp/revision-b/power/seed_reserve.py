"""Retain the actual capacitor initial charge. Initialize the diode as in the hot reference."""
from pathlib import Path
from hashlib import sha256
import json
import re
import sys

import bias
import partial


def restart(folder,voltage,grid=None):
    deck=bias.protected((folder/f'basis-{voltage}.cir').read_text(),8.)
    deck,count=re.subn(r' v\(hold_cap\)=\S+',r' v(hold_cap)=-30.0',deck)
    assert count==1
    init=float(re.search(r' v\(bias_grid\)=(\S+)',deck)[1])
    if grid is not None:
        deck,count=re.subn(r' v\(bias_grid\)=\S+',f' v(bias_grid)={grid}',deck)
        assert count==1
        init=grid
    case=dict(line=voltage,seed=-30.,grid_IC_V=init,fault='C28 short',step=35e-6,uF=8.)
    key=sha256((bias.fixture_hash(deck)+json.dumps(case)+sha256(Path(bias.__file__).read_bytes()+Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    path=folder/f'holdseed-{voltage}-{key[:10]}.json'
    if path.exists() and (row:=json.loads(path.read_text()))['key']==key:return row
    print('partial',case,flush=True)
    trip=bias.detect(deck,case['fault'],case['step'])
    assert all(trip['commands_s'].values())
    measured=bias.stress(case,deck,max(trip['commands_s'].values()))
    row=dict(case=case,key=key,trip=trip,observed=measured)
    path.write_text(json.dumps(row,allow_nan=False))
    print('done',voltage,measured['prior_reserve_V'],max(v['plate_W']['mean100_max_after'] for v in measured['tubes'].values()),flush=True)
    return row


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for v in sys.argv[2:]:
        restart(folder,int(v) if '.' not in v else float(v))
