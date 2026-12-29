"""Compare the actual KiCad fills after DRC with the existing Power review."""
from collections import Counter
from pathlib import Path
import math,sys,re
from staging import L,PCB,SOURCE,digest,guard
from overlay import MOVES,segments,key,GROUPS
from loopviz.io.base import load_board
from shapely import box,Point,union_all
sys.path.insert(0,str(L/'clearance/factory'))
from hv_inventory import groups,adjacent
from hv_ground import fills,islands
from hv_neck import section
from hv_coupling import layers,capacitance,delta
from mesh import digest as copper_hash


def same_routes(b):
    return Counter(key((t.net,t.layer,t.width,t.start,t.end))for t in b.tracks)


def identity(a,b,groups):
    assert a.stackup==b.stackup and not b.stackup.defaults_used and a.edge==b.edge
    assert a.vias==b.vias and not a.arcs and not b.arcs
    initial,final=same_routes(a),same_routes(b)
    assert initial-final==Counter(map(key,segments(0,groups))) and final-initial==Counter(map(key,segments(1,groups)))
    old,new=copper_hash(a),copper_hash(b)
    assert old.keys()==new.keys()and len(old)==115
    edits=sorted(k for k in old if old[k]!=new[k])
    assert edits==['B_RAW','B_SCREEN','GND'],edits
    previous,current=({f.ref:f for f in board.footprints}for board in (a,b))
    assert previous.keys()==current.keys()and len(current)==212
    assert {r for r in previous if previous[r]!=current[r]}==set(MOVES)
    for r in MOVES:
        left,right=previous[r],current[r]
        assert [(p.number,p.net,p.drill,p.size,p.shape)for p in left.pads]==[(p.number,p.net,p.drill,p.size,p.shape)for p in right.pads]
        assert (right.x,right.y,right.angle)==MOVES[r][1]
        assert [p.net for p in right.pads]==['B_RAW','B_SCREEN']
        assert all(p.angle==right.angle and p.drill==1.25 and p.size==(2.3,2.3) for p in right.pads)
    return dict(total_nets=len(old),updated=edits,changed_hashes={k:[old[k],new[k]]for k in edits},
        parts=len(current),moved=sorted(MOVES),vias=len(b.vias),layers=len(b.copper_layers),
        tracks=[len(a.tracks),len(b.tracks)],removed=sum((initial-final).values()),added=sum((final-initial).values()),
        lengths_mm={n:[sum(math.dist(t.start,t.end)for t in board.tracks if t.net==n)for board in (a,b)]for n in edits})


def projection(a,b):
    rows=[]
    for board in (a,b):
        groups_by_layer=groups(board)
        rows.append(adjacent(board,groups_by_layer))
    prior,final=({tuple(item['upper']+item['lower']):item for item in row}for row in rows)
    def area(x,k):return x.get(k,{}).get('area_mm2',0)
    changed=[dict(features=k,before_mm2=area(prior,k),after_mm2=area(final,k))for k in sorted(set(prior)|set(final))
             if abs(area(prior,k)-area(final,k))>1e-6]
    la,lb=layers(a),layers(b)
    changed_geometry=union_all([x[n].symmetric_difference(y[n])for x,y in zip(la,lb)for n in ('GND','B_RAW','B_SCREEN')if n in x])
    ca,ea=capacitance(a,la,changed_geometry)
    cb,eb=capacitance(b,lb,changed_geometry)
    return dict(adjacent_hv_pairs=list(map(len,rows)),changes=changed,
        capacitance_columns=['area_mm2','face_pF','dielectric_pF'],pair_change=delta(ca,cb),
        worst_projection_disagreement_mm2=max(ea,eb),impact_box=list(changed_geometry.bounds))


def plane(a,b):
    ia,ib=fills(a),fills(b)
    assert ia.keys()==ib.keys()and len(ia)==5
    strip=box(117,60,216,102)
    quiet=box(0,0,117,102)
    data={}
    for layer in ('In1.Cu','In6.Cu'):
        old,new=ia[layer,'GND'],ib[layer,'GND']
        missing=old.difference(new)
        added=new.difference(old)
        pads={}
        for p in b.pads():
            if p.id in ('J1107.1','C29.2','C30.2','J1111.1','D510.1','D510.2','D511.1','D511.2'):
                disk=Point(p.x,p.y).buffer(6.,quad_segs=48)
                pads[p.id]=dict(removed_distance_mm=p.geom.distance(missing),
                    fixed_disk_before_after_mm2=[disk.intersection(g).area for g in (old,new)])
        data[layer]=dict(fill_area_mm2=[old.area,new.area],removed_mm2=missing.area,added_mm2=added.area,
            strip_removed_mm2=strip.intersection(missing).area,strip_added_mm2=strip.intersection(added).area,
            west_delta_mm2=old.symmetric_difference(new).intersection(quiet).area,pads=pads)
    flags={}
    for n in ('B_SCREEN','B_RECT'):
        trace=union_all([t.geom for t in b.tracks if t.net==n and t.layer=='In5.Cu'and max(t.start[0],t.end[0])>159])
        gap=trace.distance(ib['In6.Cu','GND'])
        flags[n]=dict(gap_mm=gap,overlap_mm2=trace.intersection(ib['In6.Cu','GND']).area)
        assert gap>.599997,(n,gap)
    assert section(a)==section(b)
    return dict(planes=data,windows=flags,neck=section(b),In6_nodes=[islands(f['In6.Cu','GND'],board)for f,board in [(ia,a),(ib,b)]])


def local(board):
    by_id={p.id:p for p in board.pads()if p.number}
    diodes={k:p for k,p in by_id.items() if p.ref in MOVES}
    result={}
    for key,p in diodes.items():
        def labeled():
            for pad in board.pads():
                if pad.net!=p.net and pad.number:
                    yield p.geom.distance(pad.geom),pad.id,pad.net,'all common pads'
            for t in board.tracks:
                if t.net!=p.net:
                    yield p.geom.distance(t.geom),'track',t.net,t.layer
            for v in board.vias:
                if v.net!=p.net:
                    yield p.geom.distance(v.geom),'via',v.net,'barrel'
        result[key]=dict(net=p.net,xy=(p.x,p.y),nearest_other_pad_track_via=min(labeled()))
    d=diodes['D511.1']
    land=d.geom.distance(by_id['J1111.1'].geom)
    cathode=diodes['D510.1']
    anode=diodes['D510.2']
    pair=cathode.geom.distance(anode.geom)
    negative=by_id['C29.2']
    raw_gap=math.hypot(anode.x-negative.x,anode.y-negative.y)-negative.size[0]/2-anode.size[0]/2
    holes=[p for p in board.pads()if p.kind=='np_thru_hole'and p.ref in ('C29','C30')]
    feed=union_all([t.geom for t in board.tracks if t.net=='B_RAW'and t.layer=='In3.Cu'])
    return dict(pads=result,J1111_to_D511_mm=land,D510_between_lands_mm=pair,short_passage_copper_mm=raw_gap,
        short_passage_spare_mm=raw_gap-(5.5*2+.9),
        slots_mm={h.ref:h.geom.distance(feed)for h in holes},
        exposed_tracks_under_max_can={n:sorted({t.net for t in board.tracks if t.layer in ('F.Cu','B.Cu')and t.geom.distance(Point(x,61.50126))<11.5})for n,x in [('C29',184.67),('C30',211.53)]})


def measure(out,groups=GROUPS):
    guard()
    first,last=[load_board(path/PCB)for path in (SOURCE,out)]
    import fault
    return dict(barrels=[fault.check(first),fault.check(last)],legs=[fault.legs(first),fault.legs(last)],identity=identity(first,last,groups),planes=plane(first,last),projection=projection(first,last),
        local=[local(first),local(last)])


def probe(out,groups=GROUPS):
    import json
    d=measure(out,groups)
    print('barrels',d['barrels'])
    print('identity',d['identity'])
    print('adjacent',d['projection'])
    print('plane',d['planes'])
    print('local',d['local'][1])
