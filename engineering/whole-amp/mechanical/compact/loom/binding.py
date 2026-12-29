"""Read the fitted electrical contacts without modifying any board."""
import csv,sys
from pathlib import Path
from collections import defaultdict
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
sys.path.insert(0,str(HERE.parent))
from sources import B,W,read,digest,inputs
from assembly import arrange,rotate
from geometry import grow,block,inside
SLOTS=B/'build-review/evidence/contacts.csv'
ORDER={'main':'Main','power':'Power','reverb':'reverb'}

def fitted(plan):
    groups=defaultdict(dict)
    with SLOTS.open(encoding='utf-8-sig',newline='')as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==182
    for r in rows:
        key=r['header']
        pin=int(r['pin'])
        host=ORDER[r['board']]
        assert key in plan['boards'][host]['ports'] and pin not in groups[key]
        groups[key][pin]=dict(net=r['net'],body=host,destination=r['far_end'])
    assert len(groups)==57 and sum(r['net']=='EMPTY' for m in groups.values()for r in m.values())==20
    for host in ORDER.values():
        assert plan['boards'][host]['ports'].keys()<=groups.keys()
    return groups

def setup():
    config=read(HERE.parent/'layout.json')
    base=inputs()
    plan=arrange(config,base)
    term=rotate(plan,config['speaker'])['terminal_bound']
    return config,plan,term,fitted(plan)
