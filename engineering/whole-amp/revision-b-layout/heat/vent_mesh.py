"""Extract the Main trial stack. Model the two routed holes as unplated circular cuts."""
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from math import pi
import hashlib
import sys
from shapely import Polygon,Point,union_all
import mesh
from adapter import sha,read,dump,load_board,E

BASE=E.parent
BOARD=BASE/'main-review/main/Main_B.kicad_pcb'
PREFIX='main-vent-'
GEO=E/(PREFIX+'geometry.json')
AUDIT=E/(PREFIX+'audit.json')
CHECK=E/(PREFIX+'check.json')
REVIEW=E/'main-review.json'
STACK=E/'main-vent-stack.json'


def inputs():
    names=[Path(__file__),Path(mesh.__file__),mesh.ROOT/'adapter.py',mesh.ROOT/'tie.py',BOARD,GEO,AUDIT,
           CHECK,REVIEW,E/'main-geometry.json',E/'thermal-stack.json']
    return {str(n.relative_to(BASE)):sha(n)for n in names}


def verify():
    g=read(GEO)
    a=read(AUDIT)
    b=read(CHECK)
    p=read(REVIEW)
    assert sha(BOARD)==g['pcb_hash']==a['pcb_hash']==b['pcb']==p['board_hash']
    assert g['audit_hash']==sha(AUDIT) and not any(r['release']or r['hardware_verified']for r in (a,b,p,g))
    assert a['source_hash']==read(E/'main-geometry.json')['pcb_hash']
    assert a['edge_circles']==g['edge_circles']==sorted([*xy,b['diameter_mm']/2]for xy in b['centers'].values())
    assert len(g['edge_circles'])==2 and b['diameter_mm']==4.
    return g,a


def outline(board,geo):
    outer=Polygon(geo['outline'])
    assert outer.is_valid and outer.bounds[:2]==(0,0)and board.edge.is_valid
    assert board.edge.geom_type=='Polygon' and len(board.edge.interiors)==2
    assert Polygon(board.edge.exterior).symmetric_difference(outer).area<.005
    ports=geo['edge_circles']
    ideal=sum(pi*r*r for x,y,r in ports)
    rings=union_all([Point(x,y).buffer(r,quad_segs=128)for x,y,r in ports])
    shape=outer.difference(rings)
    assert shape.is_valid and len(shape.interiors)==2
    diff=board.edge.symmetric_difference(shape).area
    assert abs(rings.area-ideal)<.001 and diff<.17
    for x,y,r in ports:
        hole,=[Polygon(i) for i in board.edge.interiors if Polygon(i).contains(Point(x,y))]
        assert hole.centroid.distance(Point(x,y))<.001 and abs(hole.area-pi*r*r)<.09
    return shape,dict(ideal_mm2=ideal,thermal_mm2=rings.area,loopviz_mm2=outer.area-board.edge.area,
             comparison_mm2=diff,circles_mm=ports)


@contextmanager
def masks():
    geo,audit=verify()
    sums=defaultdict(float)
    for q in audit['planes']:sums[q['layer']]+=q['filled_mm2']
    original=mesh.geometry
    notes={}
    def pcb(tag):
        assert tag=='main'
        return BOARD
    def fetch(path):
        if path.name=='main-geometry.json':return geo
        if path.name=='main-audit.json':return dict(planes=[dict(layer=k,filled_mm2=v)for k,v in sums.items()])
        raise ValueError(path)
    def geometry(tag,b):
        shape,details=outline(b,geo)
        notes.update(details)
        def polygon(data):
            assert data==geo['outline']
            return shape
        with patch.object(mesh,'Polygon',polygon),patch.object(b,'edge',shape):
            return original(tag,b)
    def fingerprint(tag):
        assert tag=='main'
        return hashlib.sha256(''.join(inputs().values()).encode()).hexdigest()
    with (patch.object(mesh,'read',fetch),patch.object(mesh,'pcb',pcb),
          patch.object(mesh,'geometry',geometry),patch.object(mesh,'stamp',fingerprint),
          patch.object(mesh,'actual',lambda tag:load_board(pcb(tag)))):
        yield notes


def check(folder):
    stage=folder/'vent'
    geo,audit=verify()
    q=read(STACK)
    assert q['inputs']==inputs() and q['version']==mesh.version()
    assert q['stats']['pcb_hash']==geo['pcb_hash'] and q['planes']==audit['planes']
    assert not q['release'] and not q['hardware_verified']
    with masks():
        assert q['stats']['key']==mesh.stamp('main')
        for h in mesh.H:
            path=mesh.path(stage,'main',h)
            assert sha(path)==q['cache'][path.name]
    return stage,q


def make(folder):
    stage=folder/'vent'
    stage.mkdir(exist_ok=True)
    before=inputs()
    geo,audit=verify()
    old=read(E/'thermal-stack.json')['boards']['main']
    original=mesh.actual('main')
    updated=load_board(BOARD)
    assert original.stackup==updated.stackup and not updated.stackup.defaults_used
    assert len(updated.pads())==len(original.pads())+4
    assert len(updated.vias)==len(original.vias)
    with masks()as notes:
        stats=mesh.build('main',stage)
    assert stats['plate_count']==old['plate_count']+4
    assert stats['pcb_hash']==geo['pcb_hash'] and inputs()==before
    delta=old['net_area_mm2']-stats['net_area_mm2']
    pads=[p for ref in ('R145','R146')for p in geo['parts'][ref]['pads']]
    holes=sum(pi*(p[7]/2)**2 for p in pads)
    assert abs(delta-notes['thermal_mm2']-holes)<.003,(delta,notes,holes)
    dump(STACK,dict(stats=stats,planes=audit['planes'],openings=notes,lost_area_mm2=delta,
           extra_drill_area_mm2=holes,inputs=before,version=mesh.version(),cache={
              p.name:sha(p)for h in mesh.H for p in [mesh.path(stage,'main',h)]},release=False,hardware_verified=False))
    return check(folder)


if __name__=='__main__':
    f=Path(sys.argv[1])
    path,r=check(f) if '--check' in sys.argv else make(f)
    print('vent_mesh.py',r['stats']['plate_count'],r['openings'],r['lost_area_mm2'],flush=True)
