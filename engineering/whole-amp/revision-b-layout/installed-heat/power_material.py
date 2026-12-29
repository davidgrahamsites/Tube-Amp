"""Extract the filled copper, two routed openings, 20 slots and additional plated via on Power."""
from contextlib import contextmanager
from math import pi
from power_paths import *
import grid_board as adapter
from grid_board import mesh
PREVIOUS=base.E/'stack.json'
GEO=E/'revised-geometry.json'
AUDIT=E/'revised-power.json'
FILE=E/'power-stack.json'


def contract():
    target=checked()
    geo=read(GEO)
    audit=read(AUDIT)
    assert geo['pcb_hash']==audit['pcb_hash']==target and geo['audit_hash']==sha(SOURCE)
    assert all(sha(L/k)==v for k,v in audit['inputs'].items())
    assert (audit['vias'],audit['numbered_pads'])==(79,546)
    assert audit['reader']==sha(HERE/'corrected_readback.py')
    assert len(read(L/'power-fit/evidence/mechanical.json')['slots'])>0
    paths=[GEO,AUDIT,SOURCE,Path(__file__),Path(mesh.__file__),Path(adapter.__file__),base.SOURCE/'identity.json',PREVIOUS,C/'adapter.py',C/'tie.py',HERE/'power_paths.py']
    return dict(inputs={str(q.relative_to(L)):sha(q)for q in paths},revision=version(),pcb_hash=target,**HOLD)


class Source:
    def __truediv__(self,key):
        return {'power-geometry.json':GEO,'power-audit.json':AUDIT}[key]


@contextmanager
def mapped():
    with patch.multiple(adapter,E=Source(),NATIVE=POWER),adapter.drawing():yield


def build(folder):
    folder.mkdir(exist_ok=True,parents=True)
    start=contract()
    old=read(PREVIOUS)['stats']
    assert old['pcb_hash']==sha(PRE)
    parent,board=map(load_board,(PRE,POWER))
    assert board.stackup==parent.stackup and not board.stackup.defaults_used and not board.warnings
    assert all(len(p.edge.interiors)==2 for p in (parent,board))
    assert len(board.vias)==len(parent.vias)+1
    new=[v for v in board.vias if (v.x,v.y,v.drill)not in {(w.x,w.y,w.drill)for w in parent.vias}]
    assert [(v.x,v.y,v.drill)for v in new]==[(321.,78.5,.4)]
    with mapped():now=mesh.build('power',folder)
    assert start==contract()and now['plate_count']==old['plate_count']+1
    assert all(now[k]==old[k]for k in ('outline_box_mm','foil_mm','center_z_mm'))
    loss=old['net_area_mm2']-now['net_area_mm2']
    assert abs(loss-pi*.4**2/4)<.002,(loss,now['plate_count'])
    delta={k:v-old['layer_area_mm2'][k]for k,v in now['layer_area_mm2'].items()}
    signed=dict(**start,stats=now,net_loss_mm2=loss,delta_copper_mm2=delta,
        arrays={k.name:sha(k)for h in mesh.H for k in [mesh.path(folder,'power',h)]})
    FILE.write_text(json.dumps(signed,sort_keys=True,indent=1,allow_nan=False)+'\n')


def verify(folder):
    data=read(FILE)
    assert all(data[k]==v for k,v in contract().items())
    with mapped():
        assert data['stats']['key']==mesh.stamp('power')
        for h in mesh.H:
            path=mesh.path(folder,'power',h)
            assert data['arrays'][path.name]==sha(path)
    return data


if __name__=='__main__':
    assert __debug__
    destination=Path(sys.argv[1])/'board/mated'
    if '--check'not in sys.argv:build(destination)
    record=verify(destination)
    print('power_material.py',record['stats']['plate_count'],record['net_loss_mm2'],record['delta_copper_mm2'],flush=True)
