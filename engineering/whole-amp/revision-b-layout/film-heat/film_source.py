"""Read the signed Power fit and the exact Main and Reverb drawings used for comparison."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
ROOT=L/'film-review'
PRIORS=L/'installed-heat'
PARENT=PRIORS/'evidence'
ASSEMBLY=L/'mated-review'
F=L/'film-fit'
PROJECT=F/'evidence/project.json'
PINS=F/'evidence/identity.json'
OLD=PARENT/'revised.json'
PCB=Path('power/PowerControl_B.kicad_pcb')
TARGET=ROOT/PCB
PRE=ASSEMBLY/PCB
GEOMETRY=E/'power-geometry.json'
AUDIT=E/'power-audit.json'
HOLD=dict(release=False,operation_authorized=False,hardware_verified=False)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
sys.path.insert(0,str(PRIORS))


def inspect():
    part,parent,record=map(read,(PINS,OLD,PROJECT))
    assert all(not v[k] for v in (part,parent,record) for k in HOLD)
    assert sha(PRE)==record['parent']==part['parent']==parent['boards']['power']['board_hash']
    assert all(sha(ASSEMBLY/k)==v for k,v in parent['candidate'].items())
    assert all(sha(ASSEMBLY/k)==v for k,v in record['inputs'].items())
    assert all(sha(L/k)==v for k,v in record['factory'].items())
    files=record['candidate']
    assert all(sha(ROOT/k)==v for k,v in files.items())
    assert set(files)<=set(parent['candidate'])
    assert {k for k,v in files.items()if parent['candidate'][k]!=v}=={str(PCB)}
    assert sha(TARGET)==files[str(PCB)]==record['readback']['board_hash']==part['candidate']
    assert record['kicad']=='10.0.6'
    checks=record['readback']['checks']
    assert not any(checks[k]['exit']or checks[k]['violations']for k in ('sch','pcb'))
    assert not any(checks['pcb'][k]for k in ('unconnected_items','schematic_parity','ignored_checks'))
    assert part['inner_cuts']==[2,17]and part['fixed_h4']==[3.7,72.2]
    assert part['footprints']==215 and part['unique_pins']==525 and part['physical_lands']==546
    assert part['vias'][0]==79 and part['vias'][1]==76
    return part,record


def publish(path,doc,test):
    txt=json.dumps(doc,allow_nan=False,ensure_ascii=False,sort_keys=True,indent=1)+'\n'
    if not test:path.write_text(txt)
    assert path.read_text()==txt
