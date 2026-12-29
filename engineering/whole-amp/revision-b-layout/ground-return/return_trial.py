"""Trial a single new ground via and parallel copper in the checked film assembly."""
from pathlib import Path
import json,sys,tempfile
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path[:0]=[str(L/'film-fit'),str(L/'film-heat')]
import trial
from fit_native import Copper
from film_source import inspect,sha,ROOT,TARGET,PCB,HOLD
BASE='38612d0dcb108d335e55fef2b58e2e56150943ff01c65e19c8e066c0579f70a3'
VIA=(125.3,69.6)
END=(142.75,92.6)
ROWS=[
 ('B_SCREEN','In1',.8,118.2,65.5,150.245),
 ('B_PRE','In2',.5,60.32,66.,140.02),
 ('B_RAW','In3',.9,90.8,66.,168.725),
 ('SCREEN_LIMITED','In4',.4,110.58,65.5,155.26),
 ('SCREEN_MON','In5',.4,102.96,65.5,147.64),
 ('B_EARLY','B',.5,52.7,66.,132.4)]


def route(doc,bevel=True):
    assert sha(TARGET)==BASE
    c=Copper(doc)
    y=63.
    for name,l,w,left,v,right in ROWS:
        c.drop(name,l,(left,v,right,v))
        d=round(v-y,5)
        c.add(name,l,w,(left,v),(118.6,v),(round(118.6+d,4),y),(round(132.-d,4),y),(132.,v),(right,v))
    c.drop('GND','In6',(125.3,61.1,125.3,86.35))
    c.add('GND','In6',.9,(125.3,61.1),VIA,(125.3,86.35))
    c.via('GND',*VIA)
    for l in ('In2','In3','In4','In5'):
        corner=[(125.3,84.25),(127.4,86.35)]if bevel else [(125.3,86.35)]
        c.add('GND',l,.9,VIA,*corner,(134.15,86.35),(134.65,86.85),(137.,86.85),END)
    return c.finish()


def issue(where):
    _,record=inspect()
    assert sha(TARGET)==BASE
    for key,value in record['candidate'].items():
        path=where/key
        path.parent.mkdir(parents=True,exist_ok=True)
        if key==str(PCB):path.write_text(route(TARGET.read_text()))
        else:
            path.write_bytes((ROOT/key).read_bytes())
            assert sha(path)==value
    return where/PCB


def screen(cli,keep=None):
    with tempfile.TemporaryDirectory(prefix='.film-fit-',dir=L)as tmp:
        path=issue(Path(tmp))
        digest=sha(path)
        report=trial.refill(cli,path)
        issues=sum((report[k]for k in ('violations','unconnected_items','schematic_parity')),[])
        print('return_trial.py',digest,sha(path),'issues',len(issues),flush=True)
        for v in issues[:30]:
            print(v['type'],v['description'],[(x['description'],x['pos']['x'],x['pos']['y'])for x in v['items']])
        if issues:return False
        if keep is not None:
            keep.parent.mkdir(exist_ok=True,parents=True)
            keep.write_bytes(path.read_bytes())
            assert sha(keep)==sha(path)
        return True


if __name__=='__main__':
    assert __debug__
    dest=Path(sys.argv[2])/'board/return/PowerControl_B.kicad_pcb'if len(sys.argv)>2 else None
    if not screen(sys.argv[1],dest):sys.exit(1)
