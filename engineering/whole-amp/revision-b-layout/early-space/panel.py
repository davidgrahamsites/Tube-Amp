"""Read two immutable KiCad snapshots through the LoopViz parser only. Dimensions in mm."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

from shapely.geometry import LineString,Point,box
from loopviz.io.base import load_board
from loopviz.geometry import shapes

D=Path(__file__).resolve().parent
L=D.parent
R=L.parent/'revision-b'
CACHE=Path.home()/'Library/Caches/RenegadeEngineering/current'
NAME='power/PowerControl_B.kicad_pcb'
SOURCE=L/'discharge-review'/NAME
CANON=L/'early-review'/NAME
TARGET=CACHE/'trial-Early/engineering/whole-amp/revision-b-layout/early-feed'/NAME
GUARD=CANON if CANON.exists()else CACHE/'trial-Guard/engineering/whole-amp/revision-b-layout/early-feed'/NAME
OLD='c3a60aa3fb7718cc229c861f5ff0b43c208138d05617db9f1d5f4774d4e61ab6'
NEW='aa3b2515d7f9f99881c7fde2d20ee5efed341ad3acc3d5391070ee46e1173c17'
FINAL='af0642679398c2ecb716f02201d664a78860d1f691c251866193469723f9af31'
LAYERS=('F.Cu',*(f'In{i}.Cu'for i in range(1,7)),'B.Cu')
PLATES=('B_PRE','B_EARLY','EARLY_A','EARLY_B')
KEYS=PLATES+('HREF',)
REFS=('R17','R550','R551','R552')
MOUNTS=tuple(f'H{i}'for i in range(1,7))
sys.path.insert(0,str(R/'rules'))
import spacing


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def canonical(net):
    return net.split('/')[-1]if net.startswith('/04    Screen and preamp filters/EARLY_') else net


def levels(path):
    project=json.loads(path.with_suffix('.kicad_pro').read_bytes())['net_settings']
    codes={canonical(q['pattern']):q['netclass']for q in project['netclass_patterns']}
    rules=path.with_suffix('.kicad_dru').read_text().splitlines()
    for net in KEYS if path!=SOURCE else ('B_PRE','B_EARLY','HREF'):
        assert codes[net]==('elevation'if net=='HREF'else 'plates')
        for key in ('clearance (min 5.5mm)','creepage (min 5.5mm)'):
            assert any(key in rule and net in rule for rule in rules)
    assert any('plates to return' in rule and '5.5mm' in rule for rule in rules)
    return codes


def raw(path):
    assert sha(path)=={SOURCE:OLD,TARGET:NEW,GUARD:FINAL}[path]
    b=load_board(path)
    assert tuple(b.copper_layers)==LAYERS and not b.warnings and not b.arcs
    assert not b.stackup.defaults_used and len(b.stackup.dielectrics)==7
    assert [d.thickness_mm for d in b.stackup.dielectrics]==[.12,.20,.18,.25,.18,.20,.12]
    assert [d.thickness_mm for d in b.stackup.copper]==[.07]+[.035]*6+[.07]
    assert b.edge.is_valid and all(d.epsilon_r==4.5 for d in b.stackup.dielectrics)
    assert all(z.fills for z in b.zones)
    return b


@dataclass(frozen=True)
class Feature:
    kind:str
    net:str
    where:str
    layers:tuple
    core:object
    radius:float
    outline:object
    key:tuple

    def distance(self,other):
        return self.core.distance(other.core)-self.radius-other.radius


def primitive(x,y,w,h,r,angle):
    # Every rounded rectangle equals its central rectangle expanded by radius r.
    a,b=max(0.,w*.5-r),max(0.,h*.5-r)
    if max(a,b)<1e-9:return Point(x,y)
    s=LineString([(-a,-b),(a,b)])if min(a,b)<1e-9 else box(-a,-b,a,b)
    return shapes.place(s,x,y,angle)


def pad_radius(p):
    if p.shape=='rect':return 0.
    w,h=p.size
    if p.shape in ('circle','oval'):return min(w,h)/2
    assert p.shape=='roundrect'
    # Determine the corner radius from the straight top edge in the source land.
    local=shapes.place(shapes.place(p.geom,-p.x,-p.y,0),0,0,-p.angle)
    r=w/2-max(abs(x)for x,y in local.exterior.coords if abs(y+h/2)<1e-7)
    assert 0<=r<=min(w,h)*.5+1e-7
    return round(r,8)


def features(b):
    for p in b.pads():
        if p.kind=='np_thru_hole':continue
        r=pad_radius(p)
        c=primitive(p.x,p.y,*p.size,r,p.angle)
        key=('pad',p.id,p.x,p.y,p.size,p.angle,p.net,r)
        yield Feature('pad',canonical(p.net),p.id,tuple(p.layers),c,r,p.geom,key)
    for v in b.vias:
        loc=f'via {v.x:g},{v.y:g}'
        yield Feature('via',v.net,loc,tuple(v.layers),Point(v.x,v.y),v.diameter*.5,
                      v.geom,('via',v.net,v.x,v.y,v.diameter))
    for e in b.tracks:
        label=f'{e.start[0]:g},{e.start[1]:g}–{e.end[0]:g},{e.end[1]:g}'
        key=('track',e.net,e.layer,e.start,e.end,e.width)
        yield Feature('track',canonical(e.net),label,(e.layer,),LineString([e.start,e.end]),
                      e.width*.5,e.geom,key)
    for z in b.zones:
        for layer,s in z.fills.items():
            assert z.net and s.is_valid
            yield Feature('fill',z.net,z.name,(layer,),s,0.,s,('fill',z.net,layer,z.name))


def panel(path):
    b=raw(path)
    codes=levels(path)
    all_parts=list(features(b))
    counts=dict(Counter(q.kind for q in all_parts))
    assert all(q.net in codes or q.net.startswith('unconnected-')or not q.net for q in all_parts)
    return b,codes,all_parts,counts
