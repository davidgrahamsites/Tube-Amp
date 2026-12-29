"""Check the 1.8 degree trial separately from the fixed 0.40 mm overlay."""
from tilt import *
import opens,ground,json,branch_rules
from return_check import fingerprint,groups,adjacent
from collections import Counter
from shapely import union_all
from hv_ground import fills

FIXED=read(E/'native.json')


def check_route(b):
    center=LineString(rotated_path())
    dimensions=screen()['tilt']
    raw=set()
    cn={}
    def keep(k,id,d):
        pair=(d-W/2,id)
        if k not in cn or pair<cn[k]:cn[k]=pair
    for p in b.pads():
        if p.id in ('R546.1','C30.1'):continue
        if p.kind=='np_thru_hole':
            keep('cut',p.id,center.distance(p.geom))
        elif 'In3.Cu'in p.layers:
            if p.id in ('D510.1','D510.2'):
                assert p.angle==91.8
                aim=ORIGIN[:2]if p.id.endswith('.1')else ANCHOR
                assert math.dist(aim,(p.x,p.y))<1e-6
            if p.net!='B_RAW':
                if p.id=='D510.2':
                    assert p.size==(2.3,2.3) and p.shape=='oval'
                    keep('other_copper',p.id,center.distance(Point(p.x,p.y))-p.size[0]/2)
                else:keep('other_copper',p.id,center.distance(p.geom))
            if p.drill:
                d=center.distance(Point(p.x,p.y))-p.drill/2
                keep('barrel',p.id,d)
                if p.net!='B_RAW':keep('other_barrel',p.id,d)
    for v in b.vias:
        if 'In3.Cu'in v.layers:
            d=center.distance(Point(v.x,v.y))-v.drill/2
            keep('barrel','via '+v.net,d)
            if v.net!='B_RAW':
                keep('other_barrel','via '+v.net,d)
                keep('other_copper','via '+v.net,center.distance(v.geom))
    for t in b.tracks+b.arcs:
        if t.layer=='In3.Cu'and t.net!='B_RAW':
            keep('other_copper',t.net+' track',center.distance(t.geom))
    for z in b.zones:
        if 'In3.Cu'in z.fills and z.net!='B_RAW':keep('other_copper',z.net,center.distance(z.fills['In3.Cu']))
    assert b.edge.covers(center)
    keep('board_edge','Edge.Cuts',center.distance(b.edge.boundary))
    assert abs(dimensions['slot_mm']-cn['cut'][0])<.0001
    assert abs(dimensions['anode_mm']-cn['other_copper'][0])<.0001,(dimensions,cn)
    return cn


def controls(b):
    planes=fills(b)
    out={}
    for net in ('B_SCREEN','B_RECT'):
        tracks=union_all([t.geom for t in b.tracks if t.net==net and t.layer=='In5.Cu'and max(t.start[0],t.end[0])>159])
        out[net]=dict(gap=tracks.distance(planes['In6.Cu','GND']),overlap=tracks.intersection(planes['In6.Cu','GND']).area)
    endpoint=Point(198.125,59.76)
    distance=endpoint.distance(Point(ANCHOR))
    return dict(planes=out,anode_track_offset_mm=distance,inside_hole_spare_mm=1.25/2-distance)


def record(out,a,b,drc):
    native=out/PCB
    assert native.resolve().is_relative_to(CACHE)
    assert a.edge==b.edge and a.stackup==b.stackup and a.vias==b.vias
    assert {p.ref for p in a.footprints if p not in b.footprints}=={'D510'}
    def tracks(c):return Counter(overlay.key((t.net,t.layer,t.width,t.start,t.end))for t in c.tracks)
    first,second=tracks(a),tracks(b)
    assert first+Counter(map(overlay.key,changes(False)))==second+Counter(map(overlay.key,changes(True)))
    assert all(digest(out/name)==h for name,h in guard()['candidate'].items()if name!=str(PCB))
    raw=fingerprint(b)
    hv=adjacent(b,groups(b))
    measured=check_route(b)
    parts=ground.check(b)
    assert all(v['0.4']for p in parts['local'].values()for v in p['witness'].values())
    faults=opens.analyze(b)
    results=dict(reference=REFERENCE,fixed=FIXED['native'],native=digest(native),drc_exit=0,
        changed_refs=['D510'],segments=[len(a.tracks),len(b.tracks)],removed=sum((first-second).values()),added=sum((second-first).values()),vias=len(b.vias),parts=len(b.footprints),
        fixed_before_sha256=BASE,other_tracks_unchanged=True,holes_and_placements_fixed_except_D510=True,
        prior_rule_set=True,hashes={name:raw[name] for name in ['B_RAW','B_SCREEN','GND']},
        copper_controls=controls(b),GND_local=parts,route=screen(),nearest=measured,
        same_layer_limits=branch_rules.limits(),adjacent_pairs=len(hv),
        raw_pairs=[q for q in hv if 'B_RAW'in q['upper']+q['lower']],
        source_hashes={f:digest(HERE/f)for f in ('tilt.py','tilt_check.py','tilt_trial.py','opens.py','bank.py','ground.py')},
        release=False,operation_authorized=False,hardware_verified=False)
    return {'rotated-native':results,'rotated-opens':faults,'rotated-drc':drc}
