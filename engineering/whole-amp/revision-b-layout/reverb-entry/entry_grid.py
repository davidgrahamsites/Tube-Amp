"""Create a new stack only for the moved Reverb connector and capacitor."""
from contextlib import contextmanager
from unittest.mock import patch
from entry import *
sys.path[:0]=[str(L/'heat'),str(L/'current')]
import mesh,tie
from adapter import load_board,version
A=L/'evidence'
BOARD=ROOT/NAME
AT=E/'project.json'
STACK=E/'stack.json'
OLD=A/'thermal-stack.json'


def board(tag):
    assert tag=='reverb'
    return BOARD


def drawing(tag):
    b=load_board(board(tag))
    assert not b.warnings and not b.stackup.defaults_used
    assert [q.thickness_mm for q in b.stackup.copper]==[.07,.035,.035,.07]
    assert abs(b.stackup.board_thickness_mm-1.6)<1.e-7
    return b


def stamp():
    assert sha(BOARD)==read(AT)['readback']['board_hash']==read(E/'reverb-geometry.json')['pcb_hash']
    audit=read(E/'reverb-audit.json')
    assert all(sha(L/k)==v for k,v in audit['inputs'].items())and audit['pcb_hash']==sha(BOARD)
    data=[Path(__file__),AT,OLD,E/'reverb-audit.json',E/'reverb-geometry.json',Path(tie.__file__),
        Path(mesh.__file__),L/'current/adapter.py']
    return dict(inputs={str(k.relative_to(L)):sha(k)for k in data},pcb_hash=sha(BOARD),revision=version(),**HOLD)


@contextmanager
def mapped():
    with patch.multiple(mesh,pcb=board,E=E,actual=drawing),patch.object(tie,'pcb',board):
        yield


def build(path):
    path.mkdir(exist_ok=True,parents=True)
    a=stamp()
    prior=read(OLD)['boards']['reverb']
    assert prior['pcb_hash']==sha(PRE)
    with mapped():
        now=mesh.build('reverb',path)
        files=[mesh.path(path,'reverb',h) for h in mesh.H]
    assert abs(prior['net_area_mm2']-now['net_area_mm2'])<.0001
    for key in ('plate_count','foil_mm','outline_box_mm','center_z_mm'):assert prior[key]==now[key]
    diff={k:v-prior['layer_area_mm2'][k] for k,v in now['layer_area_mm2'].items()}
    rec=dict(**a,stats=now,copper_delta_mm2=diff,arrays={k.name:sha(k)for k in files})
    STACK.write_text(json.dumps(rec,indent=1,sort_keys=True,allow_nan=False)+'\n')


def verify(path):
    data=read(STACK)
    assert all(data[k]==v for k,v in stamp().items())
    with mapped():
        assert data['stats']['key']==mesh.stamp('reverb')
        for h in mesh.H:
            f=mesh.path(path,'reverb',h)
            assert data['arrays'][f.name]==sha(f)
    return data


if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[1])/'board/plug'
    if '--check'not in sys.argv:build(folder)
    data=verify(folder)
    print('entry_grid.py',data['stats']['plate_count'],data['copper_delta_mm2'],flush=True)
