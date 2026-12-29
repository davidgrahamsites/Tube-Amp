"""Confirm the seven T05 split ends against the saved carrier and every other run."""
import json,sys
from routes import LOOM,load,read
from surfaces import E
from carrier import HDR,K,TRANS,digest
from fanout import inspect,external


def study():
    cfg,p,t,rows=load()
    pins,old=inspect(cfg,p,t,rows)
    assert len(pins)==14 and len(old)==14
    assert min(v['nearest'][0] for v in pins.values())>.5
    assert min(v['other'][0] for v in pins.values())>=5.
    assert min(v['other_pair'] for v in pins.values())>0
    assert min(v['same_pair'] for v in pins.values())>.01
    neighbors,bad=external(p,rows)
    assert not bad and all(z[0]>0 for z in neighbors)
    assert not read(E/'routes.json')['installed']
    files=(E/'routes.json',K,HDR,TRANS/'footprints.json',TRANS/'placement.json')
    return dict(inputs={a.name:digest(a) for a in files},
         pins=pins,exits_checked=7,
         old_bends_passed=sum(old),new_bends_passed=14,
         other_cables=14*(len(rows)-1),under_5_mm=neighbors,
         internal_pairs=7,across_pairs=14*13//2-7,
         minimum_jacket_mm=min(r['same_pair']for r in pins.values()),
         release=False,soldered=False,phase_measured=False)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    result=study()
    s=json.dumps(result,indent=1,sort_keys=True,allow_nan=False)+'\n'
    dest=E/'landings.json'
    if sys.argv[1:]==['--save']:dest.write_text(s)
    assert dest.read_text()==s
    print(len(result['pins']),result['other_cables'],result['old_bends_passed'],
        len(result['under_5_mm']),result['minimum_jacket_mm'])
