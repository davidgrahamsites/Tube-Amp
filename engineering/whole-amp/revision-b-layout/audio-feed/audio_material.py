"""Rebuild the wider positive audio conductor. Keep the material stack and area fixed."""
from audio_paths import *
BASE=parent.E/'stack.json'
from return_material import mapped,m,mesh
from film_source import publish


def manifest(d):
    d.signed()
    files=[BASE,d.doc,E/'power-geometry.json',E/'power-audit.json',Path(__file__),
         Path(m.__file__),Path(mesh.__file__),HERE/'audio_paths.py',HERE/'audio_readback.py',
         L/'current/adapter.py',L/'current/tie.py',L/'ground-return/return_material.py']
    geo=read(E/'power-geometry.json')
    assert sha(d.board)==geo['pcb_hash']==read(E/'power-audit.json')['pcb_hash']
    assert geo['audit_hash']==sha(d.doc)
    assert geo['parts']==read(parent.E/'power-geometry.json')['parts']
    return dict(inputs={str(f.relative_to(L)):sha(f)for f in files},pcb_hash=sha(d.board),
        prior=sha(PRIOR),revision=p.version(),**HOLD)


def build(d):
    base=manifest(d)
    old=read(BASE)['stats']
    assert old['pcb_hash']==sha(PRIOR)
    one,two=map(m.load_board,(PRIOR,d.board))
    assert not two.warnings and not two.stackup.defaults_used and one.stackup==two.stackup
    assert one.edge.exterior.equals(two.edge.exterior) and len(two.edge.interiors)==len(one.edge.interiors)==17
    assert abs(one.edge.area-two.edge.area)<1.e-4
    assert {(v.x,v.y,v.drill,v.net)for v in one.vias}=={(v.x,v.y,v.drill,v.net)for v in two.vias}
    with mapped(d):stats=mesh.build('power',d.folder)
    loss=old['net_area_mm2']-stats['net_area_mm2']
    assert abs(loss)<.001 and stats['plate_count']==old['plate_count']
    assert all(stats[k]==old[k]for k in ('outline_box_mm','foil_mm','center_z_mm'))
    doc=dict(**base,stats=stats,area_lost_mm2=loss,
         arrays={f.name:sha(f)for h in mesh.H for f in [mesh.path(d.folder,'power',h)]},
         delta_mm2={k:v-old['layer_area_mm2'][k]for k,v in stats['layer_area_mm2'].items()})
    assert base==manifest(d)
    publish(E/'stack.json',doc,False)


def validate(d):
    doc=read(E/'stack.json')
    assert all(doc[k]==v for k,v in manifest(d).items())
    with mapped(d):
        assert doc['stats']['key']==mesh.stamp('power')
        for h in mesh.H:
            f=mesh.path(d.folder,'power',h)
            assert doc['arrays'][f.name]==sha(f)
    return doc


if __name__=='__main__':
    assert __debug__
    d=Audio(Path(sys.argv[1]))
    if '--check'not in sys.argv:build(d)
    print('audio_material.py',validate(d)['delta_mm2'])
