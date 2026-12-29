"""Use the revised Power and Main layouts together without touching the B1 files."""
from contextlib import contextmanager
from unittest.mock import patch
from pathlib import Path
import sys
import review_ports
import relief_heat as relief
import vent_mesh as main
from plug_stack import mesh,transfer,solid,axial,Problem,TRIALS,read,sha,pcb,E,BASE

WIDE=BASE/'wide-review/main/Main_B.kicad_pcb'
POWER=BASE/'power-review/power/PowerControl_B.kicad_pcb'
LOCATIONS={'vent':BASE/'vent-current/evidence','wide':BASE/'vent-current/wider'}
KEYS=('C141','R21','R22','R145','R146')
STACKS={k:E/f'main-{k}-stack.json'for k in LOCATIONS}


@contextmanager
def select(key,folder):
    assert key in LOCATIONS
    if key=='vent':
        yield folder
        return
    path=folder/'wide'
    path.mkdir(exist_ok=True)
    with (patch.object(main,'BOARD',WIDE),patch.object(main,'GEO',E/'main-wide-geometry.json'),
          patch.object(main,'AUDIT',E/'main-wide-audit.json'),patch.object(main,'CHECK',E/'main-wide-check.json'),
          patch.object(main,'REVIEW',E/'wide-review.json'),patch.object(main,'STACK',STACKS[key])):
        yield path


def load_main(folder,key,h):
    with select(key,folder)as work:
        stage,receipt=main.check(work)
        with main.masks():grid=mesh.load(stage,'main',h)
        geo=read(main.GEO)
        assert sha(main.BOARD)==geo['pcb_hash']==receipt['stats']['pcb_hash']
        return grid,main.BOARD,geo


def control(key):
    store=LOCATIONS[key]
    board=WIDE if key=='wide'else main.BOARD
    table=read(store/'thermal-inputs.json')
    assert table['pcb_hash']==sha(board) and not table['release']and not table['hardware_verified']
    assert sha(E/f'main-{key}-geometry.json')==sha(store/'main-geometry.json')
    assert sha(E/f'main-{key}-audit.json')==sha(store/'main-audit.json')
    for name in ['main-foil.json','main-plane.json','main-ports.json','main-ports.npz']:
        assert sha(store/name)==table['products'][name],name
    assert sha(POWER)==read(relief.RECORD)['pcb_hash']
    return table


class Transfers:
    def __init__(self,key):self.files=LOCATIONS[key]
    def __truediv__(self,name):
        base=self.files if name.startswith('main-')else relief.build.STORE if name.startswith('power-')else E
        location=base/name
        assert location.is_file()
        return location


@contextmanager
def circuit(folder,h,mode,key):
    first=control(key)
    mg,mb,mg0=load_main(folder,key,h)
    pr,pp,pg,meta=relief.control(folder)
    assert sha(pp)==sha(POWER)
    with relief.stack.masks(pr):power=mesh.load(pr,'power',h)
    # Keep one electrical power row per original resistor. Give its two physical bodies
    # distinct contact maps in gap_model. Pass all other moved pads to the network.
    base=read(E/'main-geometry.json')
    assert set(mg0['parts'])-set(base['parts'])=={'R145','R146'}
    active={**mg0,'parts':{k:mg0['parts'][k]for k in base['parts']}}
    pair={k:mg0['parts'][k]for k in KEYS}
    for x,y in [('R21','R146'),('R22','R145')]:
        assert [p[:2]for p in pair[x]['pads']]==[p[:2]for p in pair[y]['pads']]
    def material(work,tag,step):
        assert work==folder and h==step
        return mg if tag=='main'else power if tag=='power'else mesh.load(work,tag,step)
    docs={E/'power-geometry.json':pg,E/'main-geometry.json':active}
    def address(path):return docs[path]if path in docs else read(path)
    def which(tag):return mb if tag=='main'else POWER if tag=='power'else pcb(tag)
    def placement(tag):return address(E/(tag+'-geometry.json'))['parts']
    with (patch.object(solid,'load',material),patch.object(solid,'read',address),
          patch.object(transfer,'E',Transfers(key)),patch.object(transfer,'pcb',which),
          patch.object(axial,'geometry',placement),
          review_ports.bind(LOCATIONS[key],lambda tag:mg0['parts'] if tag=='main'else placement(tag))):
        p=Problem(folder,h,TRIALS[mode])
        assert len(p.ids)==430 and set(p.t.plan)=={'power','main','reverb'}
        assert p.t.plan['main']==p.t.plan['power']==.075
        assert p.air==70.
        yield p,pair
    assert control(key)==first and sha(pp)==sha(POWER)==meta['stats']['pcb_hash']


if __name__=='__main__':
    opt,key=sys.argv[2:4]
    folder=Path(sys.argv[1])
    if opt=='circuit':
        with circuit(folder,2.,'target',key) as (x,points):
            print('review_stack.py',x.n,x.t.plan,x.ids.index('C141'),list(points))
    else:
        with select(key,folder)as work:
            if opt=='build':main.make(work)
            else:assert opt=='check'
            _,receipt=main.check(work)
        print('review_stack.py',key,receipt['stats']['pcb_hash'],receipt['openings'])
