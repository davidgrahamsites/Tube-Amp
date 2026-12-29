"""Read the fixed early board. Build an alternate only as isolated geometry in memory."""
from dataclasses import dataclass, replace
from pathlib import Path
import sys
import json

from shapely.affinity import translate
from shapely.geometry import Point, LineString
D = Path(__file__).resolve().parent
L = D.parent
E = L/'early-space'
R = L.parent/'revision-b'
sys.path.insert(0,str(E))
import panel as p
import front
import slot_plan


@dataclass(frozen=True)
class Plan:
    slot_x: tuple
    y: float
    dx: float
    h4_y: float
    href_dogleg: float
    width: float = 1.30
    h4_x: float = 3.70


BASE = Plan(((10.50,34.40),(40.,53.)),72.70,0.,71.65,0.)
TRIAL = Plan(((10.80,34.55),(40.15,53.)),72.95,.15,71.90,.70)


def original():
    assert p.GUARD == p.CANON
    before = json.loads((E/'guard.json').read_bytes())
    for suffix,key in (('.kicad_pcb','pcb'),('.kicad_dru','rules'),('.kicad_pro','project')):
        assert p.sha(p.CANON.with_suffix(suffix)) == before[key]
    project=json.loads(p.CANON.with_suffix('.kicad_pro').read_bytes())
    rules=project['board']['design_settings']['rules']
    assert rules['min_groove_width']==rules['min_copper_edge_clearance']==1.
    board,classes,features,_=p.panel(p.CANON)
    assert before['mounts']['H4']['y']==BASE.h4_y
    assert before['slots'][0]['r']==.65
    assert all(x['y']==BASE.y and tuple(x['centers'])==wx
               for x,wx in zip(before['slots'],BASE.slot_x,strict=True))
    assert all(x.net=='GND' or x.core.bounds[0]>200 for x in features if x.kind=='fill')
    return board,classes,features,front.local(p.CANON)


def changes(plan):
    shift=plan.dx
    x=round(16.09+shift,6)
    y=round(68.365+shift,6)
    t=plan.href_dogleg
    return [
      ('B_EARLY','In3.Cu',.5,
        [(13.925,66.20),(16.09,68.365),(16.09,70.1)],
        [(13.925,66.20),(x,y),(x,70.1)]),
      ('EARLY_B','F.Cu',.5,[(30.14,70.1),(27.52,70.1)],
        [(30.14,70.1),(round(27.52+shift,6),70.1)]),
      ('HREF','In5.Cu',.8,[(32.875,77.375),(37.7,72.55),(37.7,67.9)],
        [(32.875,77.375)]+([(round(32.875+t,6),77.375)] if t else [])
        +[(37.7,round(72.55+t,6)),(37.7,67.9)])]


def replace_tracks(parts,plan):
    for net,layer,width,old,new in changes(plan):
        for start,end in zip(old,old[1:]):
            only,=[k for k,q in enumerate(parts)if q.net==net and q.kind=='track'
                    and q.key[2:]==(layer,start,end,width)]
            del parts[only]
        for a,b in zip(new,new[1:]):
            x,y=a
            u,v=b
            assert x==u or y==v or abs(abs(x-u)-abs(y-v))<1.e-8
            core=LineString([a,b])
            loc=f'{x:g},{y:g}–{u:g},{v:g}'
            parts.append(p.Feature('track',net,loc,(layer,),core,width/2,
                          core.buffer(width/2),('track',net,layer,a,b,width)))


def moved(parts,local,plan):
    work=[]
    for q in parts:
        if q.where.startswith('R552.'):
            assert q.kind=='pad' and q.radius==.9
            q=replace(q,core=translate(q.core,xoff=plan.dx),
                      outline=translate(q.outline,xoff=plan.dx),
                      key=(*q.key[:2],round(q.key[2]+plan.dx,6),*q.key[3:]))
        work.append(q)
    replace_tracks(work,plan)
    boxes={k:dict(q)for k,q in local.items()}
    for name,dx,dy in [('R552',plan.dx,0.),('H4',plan.h4_x-BASE.h4_x,plan.h4_y-BASE.h4_y)]:
        q=boxes[name]
        q['x']+=dx
        q['y']+=dy
        for k in ('yard','body'):
            if k in q:
                c,r=q[k]
                q[k]=(translate(c,dx,dy),r)
    return work,boxes


def slots(plan):
    return [LineString([(a,plan.y),(b,plan.y)])for a,b in plan.slot_x]


def pads(work):
    return {q.where:q for q in work if q.kind=='pad'}
