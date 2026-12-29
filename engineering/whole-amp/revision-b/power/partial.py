"""Stress an incompletely charged C440 independently of the favorable hot start."""
import json
from hashlib import sha256
from pathlib import Path
import re
import sys

import bias


def study(folder,case):
    src=(folder/f"basis-{case['line']}.cir").read_text()
    deck=bias.protected(src,case['uF'])
    seed=case['seed']
    for node in ('bias_grid','hold_cap'):
        deck,count=re.subn(rf' v\({node}\)=\S+',f' v({node})={seed}',deck)
        assert count==1
    path=folder/('partial-%s-%s.json'%(case['line'],str(seed)))
    key=sha256((bias.fixture_hash(deck)+json.dumps(case)+sha256(Path(bias.__file__).read_bytes()+Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    if path.exists() and json.loads(path.read_text())['key']==key:
        return json.loads(path.read_text())
    print('start',case,flush=True)
    trip=bias.detect(deck,case['fault'],case['step'])
    assert None not in trip['commands_s'].values()
    measured=bias.stress(case,deck,max(trip['commands_s'].values()))
    record=dict(case=case,key=key,trip=trip,observed=measured)
    path.write_text(json.dumps(record,allow_nan=False))
    print('done',case['line'],measured['prior_reserve_V'],max(v['plate_W']['mean100_max_after'] for v in measured['tubes'].values()),flush=True)
    return record


if __name__=='__main__':
    folder=Path(sys.argv[1])
    rows=[study(folder,dict(line=line,seed=-30.,fault='C28 short',step=35e-6,uF=8.)) for line in (235.4,242,108,198)]
    result=dict(results=rows,hardware_verified=False,limits='Stress the initial voltage on the grid and reserve at −30 V. The native source charges both before the fault at 0.8 s. Recheck the two detectors and the late opening under this condition. Do not extend the result to an uncharged capacitor, failed interlock or mismatched tubes.')
    (bias.m.OUT/'partial-bias.json').write_text(json.dumps(result,allow_nan=False,indent=2)+'\n')
