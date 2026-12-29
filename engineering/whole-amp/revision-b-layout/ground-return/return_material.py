"""Build the three installed physical grids for the verified return drawing and an inner copper option."""
from return_paths import *
from math import pi
import film_material as m
from film_material import mesh
from film_source import publish


@contextmanager
def mapped(d):
    with patch.multiple(m,TARGET=d.board,E=d.e),m.mapped():yield


def manifest(d):
    d.signed()
    geo=d.e/'power-geometry.json'
    doc=read(geo)
    assert doc['pcb_hash']==sha(d.board)
    assert doc['parts']==read(original.GEOMETRY)['parts']
    files=[m.STACK,d.doc,geo,Path(__file__),Path(m.__file__),Path(mesh.__file__),
        L/'current/adapter.py',L/'current/tie.py',HERE/'return_paths.py']
    return dict(inputs={str(f.relative_to(L)):sha(f)for f in files},pcb_hash=sha(d.board),
        prior=sha(original.TARGET),revision=p.version(),**HOLD)


def build(d):
    original_stamp=manifest(d)
    old=read(m.STACK)['stats']
    assert old['pcb_hash']==sha(original.TARGET)
    one,two=map(m.load_board,(original.TARGET,d.board))
    assert not two.warnings and not two.stackup.defaults_used and one.stackup==two.stackup
    assert one.edge.equals(two.edge) and len(two.edge.interiors)==17
    assert len(two.vias)==len(one.vias)+1
    before={(v.x,v.y,v.drill,v.net)for v in one.vias}
    after={(v.x,v.y,v.drill,v.net)for v in two.vias}
    assert after-before=={(125.3,69.6,.4,'GND')}and not before-after
    with mapped(d):stats=mesh.build('power',d.folder)
    loss=old['net_area_mm2']-stats['net_area_mm2']
    predicted=pi*.2**2
    assert abs(loss-predicted)<.001 and stats['plate_count']==old['plate_count']+1
    assert all(stats[k]==old[k]for k in ('outline_box_mm','foil_mm','center_z_mm'))
    doc=dict(**original_stamp,stats=stats,expected_loss_mm2=predicted,area_lost_mm2=loss,
        arrays={f.name:sha(f)for h in mesh.H for f in [mesh.path(d.folder,'power',h)]},
        delta_mm2={k:v-old['layer_area_mm2'][k]for k,v in stats['layer_area_mm2'].items()})
    assert original_stamp==manifest(d)
    publish(d.e/'stack.json',doc,False)


def validate(d):
    doc=read(d.e/'stack.json')
    assert all(doc[k]==v for k,v in manifest(d).items())
    with mapped(d):
        assert doc['stats']['key']==mesh.stamp('power')
        for h in mesh.H:
            f=mesh.path(d.folder,'power',h)
            assert doc['arrays'][f.name]==sha(f)
    return doc


if __name__=='__main__':
    assert __debug__
    d=Drawing(Path(sys.argv[1]),'return')
    if '--check'not in sys.argv:build(d)
    print('return_material.py',validate(d)['delta_mm2'],flush=True)
