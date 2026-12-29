"""Read the six Main layers, new locating holes and unchanged ventilation cuts as one stack."""
from contextlib import contextmanager
from unittest.mock import patch
from math import pi
from panel import *
sys.path.insert(0,str(L/'heat'))
import vent_mesh as vm
from vent_mesh import mesh,load_board
GEO=E/'main-geometry.json'
AUDIT=E/'main-audit.json'
OLD=L/'evidence/main-wide-stack.json'
SOURCE=L/'vent-current/wider'
REVIEW=E/'project.json'
BOARD=OUT/NATIVE
PRE=P/NATIVE
STACK=E/'stack.json'


def verify():
    root=read(REVIEW)
    geo,audit=read(GEO),read(AUDIT)
    assert not any(root[k]or audit[k]for k in HOLD)
    assert root['replay']and sha(BOARD)==geo['pcb_hash']==audit['pcb_hash']==root['readback']['board_hash']
    assert all(sha(OUT/k)==v for k,v in root['candidate'].items())
    assert all(sha(L/k)==v for k,v in audit['inputs'].items())
    assert len(geo['edge_circles'])==2 and geo['edge_circles']==read(OLD)['openings']['circles_mm']
    assert (audit['numbered_pads'],audit['all_pads'])==(338,374)
    assert geo['unchanged_rows_from']==sha(PRE)==read(OLD)['stats']['pcb_hash']
    return geo,audit


def inputs():
    files=[Path(__file__),Path(vm.__file__),Path(mesh.__file__),GEO,AUDIT,OLD,REVIEW,L/'current/adapter.py',BASE]
    return {str(k.relative_to(L)):sha(k)for k in files}


@contextmanager
def mapped():
    with patch.multiple(vm,BOARD=BOARD,inputs=inputs,verify=verify),vm.masks()as notes:
        yield notes


def build(folder):
    folder.mkdir(parents=True,exist_ok=True)
    geo,audit=verify()
    before=inputs()
    prior=read(OLD)['stats']
    old,new=map(load_board,(PRE,BOARD))
    assert new.stackup==old.stackup and not new.stackup.defaults_used and not new.warnings
    assert len(new.pads())-len(old.pads())==8 and len(new.vias)==len(old.vias)==13
    with mapped()as notes:
        stats=mesh.build('main',folder)
    assert all(prior[k]==stats[k]for k in ('plate_count','foil_mm','outline_box_mm','center_z_mm'))
    net=stats['net_area_mm2']-prior['net_area_mm2']
    gain=8*pi/4*(3.**2-2*1.02**2)
    assert abs(gain-net)<.03 and before==inputs(),(gain,net)
    data=dict(inputs=before,stats=stats,planes=audit['planes'],openings=notes,actual_gain_mm2=net,
        ideal_gain_mm2=gain,arrays={q.name:sha(q)for h in mesh.H for q in [mesh.path(folder,'main',h)]},
        version=mesh.version(),**HOLD)
    STACK.write_text(json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+'\n')


def check(folder):
    geo,audit=verify()
    data=read(STACK)
    assert data['inputs']==inputs()and data['version']==mesh.version()and data['stats']['pcb_hash']==sha(BOARD)
    assert data['planes']==audit['planes']and not any(data[k]for k in HOLD)
    with mapped():
        assert data['stats']['key']==mesh.stamp('main')
        for h in mesh.H:
            f=mesh.path(folder,'main',h)
            assert data['arrays'][f.name]==sha(f)
    return data


if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[1])/'board/access'
    if '--check'not in sys.argv:build(folder)
    data=check(folder)
    print('main_grid.py',data['stats']['plate_count'],data['actual_gain_mm2'],flush=True)
