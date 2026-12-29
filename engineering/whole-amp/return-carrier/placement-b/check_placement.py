"""Compare a refilled scratch PCB with the sealed T05-A copper. No mesh solve."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json,math,sys

import sexpdata
from shapely import LineString,Point,union_all
from loopviz.io.base import load_board

D=Path(__file__).resolve().parents[1]
PCB='T05_Return.kicad_pcb'
PRO='T05_Return.kicad_pro'


def digest(p):return sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def net(o):return o.net.split('/')[-1]
def childlist(s,key):return [q for q in s[1:]if isinstance(q,list) and str(q[0])==key]
def child(s,key):
    obj,=childlist(s,key)
    return obj


def silkscreen(file,trial):
    board=sexpdata.loads(file.read_text())
    labels={}
    for fp in childlist(board,'footprint'):
        label,=[x for x in childlist(fp,'property')if x[1]=='Reference']
        assert not childlist(label,'hide') and child(label,'layer')[1]=='F.SilkS'
        assert label[2]not in labels
        labels[label[2]]=tuple(child(label,'at')[1:])
    texts=[(x[1],child(x,'layer')[1],tuple(child(x,'at')[1:]))for x in childlist(board,'gr_text')]
    if trial:
        assert len(labels)==61 and {'R15','R16'}<=set(labels)
        assert {layer for t,layer,p in texts if t.startswith('T05-B')}=={'F.SilkS','B.SilkS'}
        assert all(not t.startswith('T05-A')for t,_,_ in texts)
        assert any('NO POWER'in t for t,_,_ in texts)
        for via in childlist(board,'via'):
            assert all(str(child(child(via,'tenting'),f)[1])=='yes'for f in ('front','back'))
    return labels,Counter((t.replace('T05-B','T05-A'),layer,p)for t,layer,p in texts)


def delta(a,b,old_n,identity):
    assert len(a)==old_n and len(b)==old_n+2
    remaining=Counter(identity(x)for x in a)
    added=[]
    for x in b:
        key=identity(x)
        if remaining[key]:remaining[key]-=1
        else:added.append(x)
    assert len(added)==2 and not any(remaining.values())
    return added


def check(stage):
    old=D/'board'
    seal=read(D/'evidence/seal.json')
    assert seal['revision']=='T05-A' and all(digest(old/name)==value for name,value in seal['files'].items())
    rules=read(stage/PRO)
    assert rules==read(old/PRO)
    cfg=rules['board']['design_settings']
    assert not cfg['drc_exclusions'] and 'ignore'not in cfg['rule_severities'].values()
    assert cfg['rules']['min_track_width']==cfg['rules']['min_clearance']==.2
    report=read(stage/'drc.json')
    assert report['source']==PCB and {'error','warning'}<=set(report['included_severities'])
    assert not(report['ignored_checks']or report['violations']or report['unconnected_items'])
    la,ta=silkscreen(old/PCB,False)
    lb,tb=silkscreen(stage/PCB,True)
    assert ta==tb and len(la)==59 and {r for r,x in la.items()if x!=lb[r]}=={'U2'}
    a,b=[load_board(p/PCB)for p in (old,stage)]
    assert a.stackup==b.stackup and a.edge.equals(b.edge)
    assert [x.thickness_mm for x in b.stackup.copper]==[.07,.018,.018,.07]
    tracks=delta(a.tracks,b.tracks,202,lambda q:(net(q),q.layer,q.width,q.start,q.end))
    holes=delta(a.vias,b.vias,61,lambda q:(net(q),tuple(q.layers),q.x,q.y,q.diameter,q.drill))
    assert all(net(t)=='GND' and t.layer=='F.Cu' and t.width==.32 for t in tracks)
    assert all(net(h)=='GND' and (h.diameter,h.drill)==(.7,.3)for h in holes)
    assert sum(h.drill==.2 for h in b.vias)==32
    pads=lambda board:{(q.ref,q.number):q for q in board.pads()}
    first,p=pads(a),pads(b)
    assert len(p)==len(first)+4
    for k,q in first.items():
        r=p[k]
        assert (q.angle,q.size,q.layers,q.drill,q.kind,net(q))==(r.angle,r.size,r.layers,r.drill,r.kind,net(r))
        assert q.geom.equals(r.geom)
    changed={}
    for ref,pin,name in [('R15','12','MUTE'),('R16','1','MODE_BD')]:
        s,g,u=p[ref,'1'],p[ref,'2'],p['U2',pin]
        assert net(s)==net(u)==name and net(g)=='GND'
        assert s.size==g.size==p['R13','1'].size
        assert any(net(t)==name and LineString([t.start,t.end]).distance(Point(s.x,s.y))<1e-7 for t in a.tracks)
        line,=[t for t in tracks if g.geom.covers(Point(t.start))]
        hole,=[h for h in holes if h.geom.covers(Point(line.end))]
        changed[ref]=dict(signal=name,package_center_mm=[round((s.x+g.x)/2-90,4),round(s.y-65,4)],
            angle_deg=s.angle,pin_center_distance_mm=round(math.hypot(s.x-u.x,s.y-u.y),5),
            ground_via_mm=[round(hole.x-90,5),round(hole.y-65,5)],ground_run_mm=round(math.dist(line.start,line.end),5))
    new=[p[r,i]for r in changed for i in ('1','2')]+tracks+holes
    copper=list(p.values())+b.tracks+b.vias
    gap=min(x.geom.distance(y.geom)for x in new for y in copper if net(x)!=net(y))
    assert gap>=.2-1.e-7
    assert len(a.zones)==len(b.zones)==3
    fill=lambda q:{k:v for z in q.zones for k,v in z.fills.items()}
    f,g=fill(a),fill(b)
    for layer in ('In1.Cu','B.Cu'):
        assert f[layer].equals(g[layer]) and all(g[layer].covers(v.geom) for v in holes)
    before,after=f['In2.Cu'],g['In2.Cu']
    local=union_all([Point(h.x,h.y).buffer(.65)for h in holes])
    loss=before.difference(after)
    windows=[q for q in loss.geoms if q.area>.00001]
    assert len(windows)==2 and all(1.13<x.area<1.15 for x in windows)
    residual=before.symmetric_difference(after).difference(local).area
    assert residual<1.e-6
    assert all(after.distance(h.geom)>=.2499 for h in holes)
    return dict(status='Scratch netlist geometry only. No schematic parity or release.',
        release=False,hardware_verified=False,original_sha256=digest(old/PCB),trial_sha256=digest(stage/PCB),
        overlay_sha256=digest(Path(__file__).with_name('placement_b.py')),kicad=report['kicad_version'],
        drc_hash=digest(stage/'drc.json'),drc_counts={k:len(report[k])for k in ['ignored_checks','violations','unconnected_items']},
        same_project_rules=True,foil_um=[70,18,18,70],visible_front_refs=len(lb),moved_label='U2',
        preserved_pads=len(first),preserved_segments=len(a.tracks),preserved_vias=len(a.vias),
        new_front_copper_clearance_mm=round(gap,6),changes=changed,ground_front_width_mm=.32,
        tented_ground_via_land_and_drill_mm=[.70,.30],same_In1_B_fills=True,
        removed_drill_area_each_ground_layer_mm2=round(sum(math.pi*(h.drill/2)**2 for h in holes),9),
        In2_before_mm2=round(before.area,8),In2_after_mm2=round(after.area,8),
        In2_openings_mm2=sorted(round(x.area,8)for x in windows),In2_remote_change_mm2=residual)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:raise SystemExit('Run check_placement.py STAGE with assertions on.')
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
