"""Use a finite contact transition for difficult low-impedance bias faults."""
import sys
import json
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import re
import bias

OLD=bias.fault_deck


def contact(deck,fault,command,us):
    d=OLD(deck,fault,command)
    # Trigger falls when R40 opens. Conductance follows the actual trigger in both directions.
    action='v(trigger)'
    at=f'{bias.FAULT+1.e-6}'
    assert d.count(at+' ')==1
    d=d.replace(at+' ',f'{bias.FAULT+us*1.e-6} ')
    match=re.search(r'(?m)^Sfault (\S+) (\S+) trigger 0 loss$',d)
    assert match
    lhs,rhs=match.groups()
    # Use a smoothstep response on the same two terminals. Retain 0.1 ohm and 1 Tohm endpoints.
    stmt=f'Bfault {lhs} {rhs} I=v({lhs},{rhs})*(1p+(10-1p)*{action}*{action}*(3-2*{action}))'
    d=d.replace(match[0],stmt)
    return d


def run(folder,index,us,step):
    case=list(bias.cases())[index]
    case.update(step=step)
    trial=bias.protected((folder/f"basis-{case['line']}.cir").read_text(),case['uF'])
    print('physical slope study',index,case,us,flush=True)
    key=sha256((bias.fixture_hash(trial)+str(case)+str(us)+sha256(Path(__file__).read_bytes()+Path(bias.__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    target=folder/f'slope-{index}-{us}-{step}.json'
    if target.exists() and (row:=json.loads(target.read_text()))['key']==key:
        return row
    with patch.object(bias,'fault_deck',lambda d,f,c:contact(d,f,c,us)):
        trip=bias.detect(trial,case['fault'],step)
        assert None not in trip['commands_s'].values()
        print('detected',trip,flush=True)
        observed=bias.stress(case,trial,max(trip['commands_s'].values()))
    data=dict(key=key,case=case,transition_us=us,trip=trip,observed=observed)
    print('complete',index,observed['end_V']['b_main'],flush=True)
    target.write_text(json.dumps(data,allow_nan=False))
    return data


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for s in sys.argv[2:]:
        i,rise,step=s.split(',')
        run(folder,int(i),float(rise),float(step)*1.e-6)
