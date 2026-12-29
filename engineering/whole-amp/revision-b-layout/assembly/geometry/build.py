"""Create each reviewed STEP package and read it back. Run the independent landing check next."""
import json,sys
from references import HERE,OUT,digest,sources
from registry import registry,PKG
from passives import AXIAL,RADIAL,axial,radial,chip
from connectors import CONNECT
from semiconductors import ACTIVE
import chips,packages,formed,shapes
from solids import Package
def create(v,out):
    p=Package(v)
    method=({"mlcc":chips.build,"thickfilm":chips.build,**CONNECT,**ACTIVE,**formed.BUILD,**shapes.BUILD,**dict.fromkeys(AXIAL,axial),**dict.fromkeys(RADIAL,radial)}).get(p.style,chip)
    method(p)
    path=out/p.spec['step']
    result=p.export(path)
    return {**p.spec,**result,'sha256':digest(path)}
def build():
    d,rows,family=registry()
    outputs={}
    for k,v in sorted(family.items()):
        print('Build',k,flush=True)
        outputs[k]=create(v,PKG)
    assert {m['step']for m in outputs.values()}<={p.name for p in PKG.glob('*.step')}
    record=dict(unit='mm',file_date='Stable revision date in the STEP header',sources={**sources(),**chips.documents(),**packages.documents()},models=outputs,places=rows)
    (OUT/'models.json').write_text(json.dumps(record,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n')
    print('Reopened',len(outputs),'STEP files.',sum(v['solids']for v in outputs.values()),'solids.',flush=True)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]==['--save']
    build()
