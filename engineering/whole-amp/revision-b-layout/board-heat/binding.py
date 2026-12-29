"""Bind the established LoopViz readers to one reviewed board set per interpreter."""
from pathlib import Path
import sys,hashlib,json
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
SOURCE=L/'board-set/evidence'
OUT=L/'boards-review'
NATIVE=OUT/'power/PowerControl_B.kicad_pcb'
REF=L/'early-heat'
sys.path.insert(0,str(REF))
import early_heat as engine
from early_heat import BASE,CAN,PARENT,HOLD,read,sha,save
IDENTITY=SOURCE/'identity.json'
MAIN=L/'wide-review/main/Main_B.kicad_pcb'
REVERB=L/'cad/reverb/Reverb_B.kicad_pcb'


def check():
    pins=read(IDENTITY)
    assert pins['source']==sha(PARENT)==read(CAN/'evidence/project.json')['board_hash']
    assert pins['candidate']==sha(NATIVE)and pins['faults_detected']==23 and pins['method']==sha(L/'early-feed/identity.py')
    assert pins['changes']['H4'][0]['y_mm']==72.20 and (pins['tracks'],pins['vias'])==(1053,78)
    assert not any(pins[k]for k in HOLD)
    for source in [MAIN,REVERB]:assert sha(source)==sha(OUT/source.parent.name/source.name)
    record=SOURCE/'project.json'
    if record.exists():
        native=read(record)
        assert native['identity']==sha(IDENTITY)and native['board_hash']==pins['candidate']
        assert all(sha(OUT/k)==v for k,v in native['candidate'].items())
        assert native['checks']==read(CAN/'evidence/project.json')['checks']
        assert not any(native[k]for k in HOLD)
    return pins['candidate']


def manifest(*sources):
    data=[Path(__file__),Path(engine.__file__),IDENTITY,L/'early-feed/seat.py',MAIN,REVERB,*sources]
    return dict(pcb_hash=check(),prior=sha(PARENT),inputs={str(k.relative_to(L)):sha(k)for k in data},**HOLD)


assert not set(('plane_early','material_early','native_early','network_early')).intersection(sys.modules)
engine.E=E
engine.SITE=SOURCE
engine.NATIVE=NATIVE
engine.manifest=manifest
engine.check=check


def job(work,kind,verify):
    check()
    if kind=='plane':
        import plane_early as ground
        if not verify:ground.build(work)
        ground.verify(read(E/'ground.json'))
    elif kind=='paths':
        import network_early as current
        current.run(verify)
    else:raise KeyError(kind)
    check()


if __name__=='__main__':
    assert __debug__
    job(Path(sys.argv[1]),sys.argv[2],'--check'in sys.argv)
