"""Retain the D510 rotation and compare only the two widened branch choices."""
from collections import Counter
from bank import *
from wide import description,segments,WIDTHS,SELECTED
from return_check import fingerprint,adjacent,groups
from tilt_check import controls
from compare import tally
from shapely import Point,LineString
import branch_rules,ground,opens,tilt,wide

ROT=read(E/'rotated-native.json')


def screen(board,w):
    checks=description(w)
    near={}
    for n,layer,width,a,b in segments(w):
        L=LineString([a,b])
        def add(k,tag,d):
            hit=(float(d-width/2),tag)
            if k not in near or hit<near[k]:near[k]=hit
        add('board_edge','Edge.Cuts',L.distance(board.edge.boundary))
        for p in board.pads():
            if p.id in ('C30.1','R546.1'):continue
            if p.kind=='np_thru_hole':
                add('cut',p.id,L.distance(p.geom))
                continue
            if layer not in p.layers:continue
            if p.drill:
                h=L.distance(Point(p.x,p.y))-p.drill/2
                add('barrel',p.id,h)
                if p.net!=n:add('other_barrel',p.id,h)
            if p.net!=n:
                distance=L.distance(p.geom)
                if p.id=='D510.2':
                    assert p.size==(2.3,2.3)
                    distance=L.distance(Point(p.x,p.y))-p.size[0]/2
                add('other_copper',p.id,distance)
        for v in board.vias:
            if layer not in v.layers:continue
            h=L.distance(Point(v.x,v.y))-v.drill/2
            add('barrel',v.net+' via',h)
            if v.net!=n:
                add('other_barrel',v.net+' via',h)
                add('other_copper',v.net+' via',L.distance(v.geom))
        for t in board.tracks+board.arcs:
            if t.layer==layer and t.net!=n:add('other_copper',t.net+' wire',L.distance(t.geom))
        for z in board.zones:
            if z.net!=n and layer in z.fills:add('other_copper',z.net+' plane',L.distance(z.fills[layer]))
    assert near['other_copper'][0]>5.5 and near['cut'][0]>1 and near['barrel'][0]>.25 and near['board_edge'][0]>5.5
    assert abs(near['other_copper'][0]-checks['gaps']['anode_mm'])<1e-5
    assert abs(near['cut'][0]-checks['gaps']['slot_mm'])<1e-4
    assert checks['gaps']['cathode_mm']>ROT['route']['tilt']['cathode_mm']
    return near


def audit(before,after,out,w,prehash,report):
    assert out.resolve().is_relative_to(CACHE)
    assert before.edge==after.edge and before.stackup==after.stackup
    assert before.vias==after.vias and before.footprints==after.footprints
    original=Counter(overlay.key(t)for t in tilt.changes(False)if t[:3]==('B_RAW','In3.Cu',.4))
    replacement=Counter(overlay.key(t)for t in segments(w))
    def copper(b):return Counter(overlay.key((t.net,t.layer,t.width,t.start,t.end))for t in b.tracks)
    old,new=copper(before),copper(after)
    assert old+replacement==new+original and new>=replacement
    unchanged=guard()['candidate']
    assert all(digest(out/name)==h for name,h in unchanged.items()if name!=str(PCB))
    nets=fingerprint(after)
    assert nets['GND']==ROT['hashes']['GND']and nets['B_SCREEN']==ROT['hashes']['B_SCREEN']
    hv=adjacent(after,groups(after))
    assert not any('B_RAW'in q['upper']+q['lower']for q in hv)
    projected=controls(after)
    assert projected==ROT['copper_controls']
    tests=opens.analyze(after)
    summary=tally(tests)
    assert not tests['summary']['trace']['lost']
    assert all(set(tests['summary'][k]['lost'])=={'C29.1','C29.2','C30.1','C30.2'}for k in ['barrel','pad','lead'])
    values=description(w)
    i=600/(3*.92*220000)
    values['one_short_600_A']=i
    values['one_short_nominal_W']=i*i*values['nominal_35_mohm']/1000
    values['one_short_thin_W']=i*i*values['thin_mohm']/1000
    return dict(reference=ROT['native'],source=guard()['board_hash'],prefill=prehash,native=digest(out/PCB),
        native_checks=report,drc_exit=0,neck=w,track_counts=[len(before.tracks),len(after.tracks)],
        removed=sum((old-new).values()),added=sum((new-old).values()),unchanged=['placements','pad stacks','outline','vias','all other tracks','screen copper','ground copper','schematic'],
        vias=len(after.vias),parts=len(after.footprints),net_hashes={k:nets[k]for k in ['B_RAW','B_SCREEN','GND']},
        rules=branch_rules.limits(),nearest=screen(after,w),metrics=values,
        GND_verified_by=ROT['native'],GND_paths=ROT['GND_local'],windows=projected,
        adjacent_count=len(hv),adjacent_raw_count=0,
        branch_faults=tests,tallies=summary,
        sources={f:digest(HERE/f)for f in ('bank.py','tilt.py','wide.py','wide_check.py','wide_trial.py','opens.py')},
        release=False,hardware_verified=False,operation_authorized=False)
