"""Read signed board profiles, exact mounting datums and conservative front boxes."""
from hashlib import sha256
from math import dist
from pathlib import Path
import json,re
from shapely.geometry import Point,box,LineString
from loopviz.io.base import load_board
from loopviz.geometry.shapes import place
from loopviz.io.kicad.sexpr import parse,child,children

D=Path(__file__).resolve().parent
L=D.parent
W=L.parent
C=W.parent/'component-selection'
F=L/'fit'
P=L/'boards-review'
NATIVE=L/'board-set/evidence/project.json'
TRIAL=F/'trial.json'
SHELL=W/'three-board-layout/chassis.json'
WIDE=F/'vent/evidence/wide.json'
VENT=F/'vent/evidence/checks.json'
FILM=W/'mechanical/fit-register.json'
ORIG=L/'discharge-review/power/PowerControl_B.kicad_pcb'
GUARD=L/'early-space/guard.json'
DISK=L/'slot-budget/disk.json'
PARTS=L/'evidence/b1-positions.csv'
ROOM=L/'evidence/fit.json'
CLI=C/'current-build'
ENTRY=L/'reverb-entry/evidence/project.json'
PROPOSAL=L/'plug-review'
SOURCES=[NATIVE,ENTRY,TRIAL,SHELL,WIDE,VENT,FILM,ORIG,GUARD,DISK,PARTS,ROOM,
     CLI/'reverb-supply-header-parts.json',CLI/'switch-harness-parts.json',
     CLI/'spring-tank-header-parts.json',CLI/'spring-drive-capacitor.json',
     C/'footprints/knscha-verification.json',C/'reverb-coupling/evidence/sourcing.md',
     C/'footprints/panasonic-fr/review.md',C/'candidate-register.csv',
     W/'revision-b/early-discharge/index.html',CLI/'buy-list.csv',D/'inputs.json']


def read(file):return json.loads(file.read_bytes())
def sha(file):return sha256(file.read_bytes()).hexdigest()


def point(q,k):
    return tuple(map(float,child(q,k)[1:3]))


def bounds(h,layer):
    # Compare all drawn edges of each rectangular courtyard. Round bodies use bounding boxes.
    coords=[]
    for q in h:
        if not isinstance(q,list)or q[0]not in ('fp_rect','fp_circle','fp_line','fp_poly'):continue
        if child(q,'layer')[1]!=layer:continue
        if q[0]=='fp_circle':
            x,y=point(q,'center')
            r=dist((x,y),point(q,'end'))
            coords.extend([(x-r,y-r),(x+r,y+r)])
        elif q[0]=='fp_poly':
            coords.extend([tuple(map(float,t[1:]))for t in children(child(q,'pts'),'xy')])
        else:coords.extend([point(q,'start'),point(q,'end')])
    if not coords:return None
    u,v=zip(*coords)
    x,y,*turn=map(float,child(h,'at')[1:])
    return place(box(min(u),min(v),max(u),max(v)),x,y,turn[0]if turn else 0).bounds


def footprints(raw):
    items={}
    for text in re.findall(r'\n\t\(footprint .+?\n\t\)',raw,re.S):
        h=parse(text)
        props={t[1]:t[2]for t in children(h,'property')}
        ref=props['Reference']
        assert ref not in items
        assert child(h,'layer')[1]=='F.Cu',ref
        yard=bounds(h,'F.CrtYd')
        assert yard is not None or ref=='NT630',ref
        items[ref]=dict(value=props['Value'],name=h[1],at=point(h,'at'),
             yard=yard,body=bounds(h,'F.Fab'))
    return items


def circles(raw):
    result=[]
    for text in re.findall(r'\n\t\(gr_circle\b.+?\n\t\)',raw,re.S):
        item=parse(text)
        if child(item,'layer')[1]!='Edge.Cuts':continue
        center=point(item,'center')
        result.append((center,dist(center,point(item,'end'))))
    return sorted(result)


def board(project,tag,root=P):
    record=project['boards'][tag] if root==P else project['readback']
    path,=list((root/tag).glob('*.kicad_pcb'))
    for suffix,key in [('.kicad_pcb','board_hash'),('.kicad_pro','project_hash'),('.kicad_dru','rules_hash')]:
        f=path.with_suffix(suffix)
        assert record[key]==sha(f)==project['candidate'][str(f.relative_to(root))]
    checks=record['checks']
    assert all(checks[k]['exit']==checks[k]['violations']==0 for k in ('sch','pcb'))
    assert checks['pcb']['unconnected_items']==checks['pcb']['schematic_parity']==0
    b=load_board(path)
    assert b.edge.is_valid and not b.warnings
    raw=path.read_text()
    parts=footprints(raw)
    mounts={}
    pins={}
    for q in b.pads():
        if re.fullmatch(r'H[1-6]',q.ref):
            assert q.kind=='np_thru_hole'and q.size==(3.20,3.20)and q.drill==3.20
            x,y,u,v=parts[q.ref]['yard']
            assert abs(u-x-6.90)<1.e-6 and abs(v-y-6.90)<1.e-6
            assert dist(((x+u)/2,(y+v)/2),(q.x,q.y))<1.e-6
            mounts[q.ref]=(q.x,q.y)
        if (q.ref.startswith('JR')or q.ref in ('C29','C30'))and q.kind!='np_thru_hole':
            pins.setdefault(q.ref,{})[q.id.split('.')[-1]]=(q.x,q.y)
    assert len(mounts)==(6 if tag=='power'else 4)
    # Keep circumscribed boxes for rectangular lands. Use true radii for round lands.
    metal=[]
    for q in b.pads():
        if q.kind=='np_thru_hole':continue
        if q.shape=='circle'or(q.shape=='oval'and q.size[0]==q.size[1]):
            shape,r=Point(q.x,q.y),max(q.size)/2
        else:
            shape,r=box(*q.geom.bounds),0
        metal.append((q.id,q.net,shape,r))
    for i,q in enumerate(b.vias):
        metal.append((f'via-{i}',q.net,Point(q.x,q.y),q.diameter/2))
    assert not b.arcs
    traces={k:[]for k in ('F.Cu','B.Cu')}
    for t in b.tracks:
        if t.layer in traces:
            traces[t.layer].append((LineString([t.start,t.end]),t.width/2,t.net))
    for layer in traces:
        traces[layer].extend((z.fills[layer],0.,z.net)for z in b.zones if layer in z.fills)
    return dict(hash=record['board_hash'],metal=metal,traces=traces,outline=list(b.edge.exterior.coords),
       slots=len(b.edge.interiors),circles=circles(raw),
       mounts=mounts,pins=pins,parts=parts,footprints=len(parts))


def boards():
    signed=read(NATIVE)
    assert not signed['release'] and not signed['operation_authorized']
    maps={k:board(signed,k)for k in ('power','main','reverb')}
    assert maps['main']['hash']==read(WIDE)['subject']
    assert 'JR4'not in maps['reverb']['parts']
    assert all(x['hash']==signed['boards'][k]['board_hash']for k,x in maps.items())
    return maps


def former():
    old=footprints(ORIG.read_text())['H4']['at']
    first=read(GUARD)['mounts']['H4']
    last=read(DISK)['checked']['mounts']['H4']
    return [old,(first['x'],first['y']),(last['x'],last['y'])]

def proposed(signed):
    changes=read(ENTRY)
    assert changes['replay'] and not any(changes[q]for q in
                                  ('release','operation_authorized','hardware_verified'))
    assert changes['parent']==sha(NATIVE)
    old=signed['reverb']
    part=board(changes,'reverb',PROPOSAL)
    assert part['outline']==old['outline']==[(0.,0.),(0.,72.),(100.,72.),(100.,0.),(0.,0.)]
    assert part['mounts']==old['mounts'] and part['parts'].keys()==old['parts'].keys()
    assert set(k for k,q in part['parts'].items()if q!=old['parts'][k])=={'JR1','C601'}
    for ref,a,b in [('JR1',64.5,66.),('C601',57.3,56.)]:
        x,y=part['parts'][ref]['at']
        assert y==b and old['parts'][ref]['at']==(x,a)
    for ref,pins in part['pins'].items():
        for key,(u,v)in pins.items():
            assert old['pins'][ref][key]==(u,v-(1.5 if ref=='JR1'else 0))
    return {**signed,'reverb':part}
