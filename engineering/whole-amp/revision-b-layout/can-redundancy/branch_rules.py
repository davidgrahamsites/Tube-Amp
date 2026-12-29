"""Evaluate this branch on the checked rail. Units are mm, V, A, ohms and W."""
import csv,math
from bank import *
from shapely import LineString,Point

RULES=SOURCE/PCB.with_suffix('.kicad_dru')
PROJECT=SOURCE/PCB.with_suffix('.kicad_pro')
LEDGER=L.parent/'revision-b/evidence/conductor-ledger.csv'


def limits():
    guard()
    rules=RULES.read_text()
    pro=read(PROJECT)
    nets=pro['net_settings']
    assert [x['netclass']for x in nets['netclass_patterns']if x['pattern']=='B_RAW']==['bulk']
    spec=next(x for x in nets['classes']if x['name']=='bulk')
    route=pro['board']['design_settings']['rules']
    entry=next(k for k in csv.DictReader(LEDGER.open())if k['drawing']=='power'and k['net']=='B_RAW')
    assert spec['track_width']==W==.4 and spec['clearance']==5.5
    assert float(entry['drawing_floor_mm'])==route['min_track_width']==.3
    assert route['min_hole_clearance']==.25 and route['min_copper_edge_clearance']==1
    assert 'Minimum track' in rules and '(constraint track_width (min 0.3mm))'in rules
    assert not any('B_RAW'in line and 'track_width'in line for line in rules.splitlines())
    return dict(project_min=route['min_track_width'],ledger_min=float(entry['drawing_floor_mm']),
                bulk_default=spec['track_width'],air=spec['clearance'],edge=5.5,slot=1.,hole=.25,
                ledger=digest(LEDGER),project=digest(PROJECT),rules=digest(RULES))


def clearance(b):
    center=LineString(path())
    cut=W/2
    candidates={}
    def accept(kind,label,distance):
        row=(distance-cut,label)
        if kind not in candidates or row<candidates[kind]:candidates[kind]=row
    for p in b.pads():
        if p.id in ('C30.1','R546.1'):continue
        if p.kind=='np_thru_hole':
            accept('cut',p.id,center.distance(p.geom))
        elif 'In3.Cu'in p.layers:
            if p.net!='B_RAW':accept('other_copper',p.id,center.distance(p.geom))
            if p.drill:
                d=center.distance(Point(p.x,p.y))-p.drill/2
                accept('any_barrel',p.id,d)
                if p.net!='B_RAW':accept('other_barrel',p.id,d)
    for v in b.vias:
        if 'In3.Cu'in v.layers:
            label=f'{v.net} via {v.x},{v.y}'
            d=center.distance(Point(v.x,v.y))-v.drill/2
            accept('any_barrel',label,d)
            if v.net!='B_RAW':
                accept('other_barrel',label,d)
                accept('other_copper',label,center.distance(v.geom))
    for s in b.tracks+b.arcs:
        if s.layer=='In3.Cu'and s.net!='B_RAW':
            accept('other_copper',s.net+' trace',center.distance(s.geom))
    for z in b.zones:
        if 'In3.Cu'in z.fills and z.net!='B_RAW':
            accept('other_copper',z.name,center.distance(z.fills['In3.Cu']))
    edge=center.distance(b.edge.boundary)-cut
    x,y=198.1,59.76
    slot_axis=LineString([(206.68,61.50126),(216.38,61.50126)])
    slot=slot_axis.distance(center)-.65-cut
    pad=Point(x,y).distance(center)-1.15-cut
    span=Point(x,y).distance(slot_axis)-.65-1.15
    assert abs(candidates['cut'][0]-slot)<1e-4 and abs(candidates['other_copper'][0]-pad)<1e-4
    assert edge>=5.5 and pad>=5.5 and slot>=1. and candidates['any_barrel'][0]>=.25
    assert b.edge.covers(center)
    return dict(width=W,length=center.length,angle_deg=math.degrees(math.atan2(61.50126-y,206.68-x)),
        maximum_width=span-5.5-1,span_mm=span,exterior_edge=edge,slot=slot,pad=pad,
        nearest=candidates,combined_adverse_shift_mm={str(s):[pad-5.5-s,slot-1-s]for s in [0,.025,.05,.1]})


def demand(b):
    # Retain the earlier hot-copper convention and the 8% in-service resistance trial.
    foil=b.stackup.layer('In3.Cu').thickness_mm
    assert not b.stackup.defaults_used and foil==.035
    rho=.01724*(1+.00393*(80-20))
    line=LineString(path())
    r=rho*line.length/1000/(W*foil)
    cases={}
    for v in [480,577.74,600]:
        nominal=v/(4*220000)
        heavy=v/(4*220000*.92)
        short=v/(3*220000*.92)
        cases[str(v)]=dict(normal_A=nominal,normal_both_A=2*nominal,one_open_A=0.,
            low_all_A=heavy,one_short_A=short,one_short_drop_V=short*r,one_short_W=short**2*r)
    return dict(copper_C=80,rho_ohm_mm2_m=rho,foil=foil,branch_ohm=r,string_ohm=880000,
        assumed_R_fraction=[.92,1.08],cases=cases)
