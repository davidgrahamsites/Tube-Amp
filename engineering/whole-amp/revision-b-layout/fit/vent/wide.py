"""Check the refilled 3.65 mm trial and project the changed trace runs over both ground layers."""
import argparse
import json
from pathlib import Path
import shapely as sh
from centered import HERE, ROOT, SOURCE, adapter, native, rounded, copper, aperture, nearby
from sensitivity import BODIES, CFG, delta, check

SUBJECT='8971c4f5af52ac223e80ad680006b1fac3e22fc84e2771b5373509498d20ffb4'
OUT=HERE/'evidence/wide.json'


def segment_projection(features,prior,net,layer):
    def centerlines(items):
        traces=[o for o in items if o.name==net and o.layers==(layer,) and o.kind=='trace']
        radii={o.radius for o in traces}
        assert len(radii)==1
        return sh.union_all([o.shape for o in traces]),radii.pop()
    current,r=centerlines(features)
    before,ro=centerlines(prior)
    assert r==ro
    line=current.difference(before)
    planes={}
    for q in features:
        if q.kind!='fill' or q.name!='GND':continue
        assert q.shape.covers(line)
        seg=sh.shortest_line(line,q.shape.boundary)
        xy=list(seg.coords)
        planes[q.layers[0]]=dict(centerline_to_edge=seg.length,full_width_margin=seg.length-r,nearest_points=xy)
    assert set(planes)=={'In1.Cu','In4.Cu'}
    return dict(layer=layer,width=2*r,changed_length=line.length,
        new_centerlines=[list(a.coords) for a in sh.get_parts(line)],ground=planes)


def distance(features,a,b,layer):
    def select(ref):return [o for o in features if o.name==ref and layer in o.layers]
    return min(m.shape.distance(n.shape)-m.radius-n.radius for m in select(a) for n in select(b))


def run(source):
    path=source/'wider/main-wide.kicad_pcb'
    receipt=adapter.read(source/'wider/main-wide.json')
    geo=adapter.E/'main-wide-geometry.json'
    audit=adapter.E/'main-wide-audit.json'
    source_record=adapter.E/'main-wide-check.json'
    src=adapter.read(geo)
    native_check=adapter.read(audit)
    centered=adapter.read(HERE/'evidence/centered.json')
    translation=adapter.read(HERE/'evidence/sensitivity.json')['cases']['shorter']
    assert adapter.sha(path)==src['pcb_hash']==native_check['pcb_hash']==receipt['pcb']==SUBJECT
    assert receipt==adapter.read(source_record) and adapter.sha(audit)==src['audit_hash']
    assert adapter.sha(CFG)==receipt['inputs'][CFG.name]
    assert adapter.sha(ROOT/'native/vent_wide.py')==receipt['inputs']['vent_wide.py']
    assert adapter.sha(source/'main-vent.kicad_pcb')==centered['subject']
    assert receipt['checks']==native_check['checks']
    assert all(receipt['checks'][k]==0 for k in ('erc','violations','schematic_parity','unconnected_items','ignored_checks'))
    assert receipt['diameter_mm']==4 and receipt['fill_radius_mm']==3.65
    face=native(path,SUBJECT)
    records=face['refs']
    assert len(records)==140 and len([1 for _,k,_,_ in face['marks'] if k=='reference'])==140
    for n,v in records.items():
        assert v['xya']==src['parts'][n]['origin']
        assert [round(u,5) for u in v['court']]==src['parts'][n]['box']
    for n,xy in translation['xy'].items():assert xy==records[n]['xya'][:2]
    before,board=[adapter.load_board(p) for p in (source/'main-vent.kicad_pcb',path)]
    assert not board.warnings and len(board.edge.interiors)==2 and board.stackup.board_thickness_mm==1.6
    assert len(board.tracks)==632 and len(board.pads())==366 and len(board.vias)==13
    same=lambda b:sorted((p.id,p.net,p.kind,p.size,p.drill) for p in b.pads())
    assert same(before)==same(board) and list(board.copper_layers)==src['layers']
    cfg=adapter.read(CFG)
    prior,features=[list(copper(b,cfg)) for b in (before,board)]
    classes={c['name']:c['clearance'] for c in cfg['net_settings']['classes']}
    limits={c['pattern']:classes[c['netclass']] for c in cfg['net_settings']['netclass_patterns']}
    tracks=[(t.net,t.layer,sh.LineString([t.start,t.end]),t.width/2) for t in board.tracks]
    fit=rounded(check((0,0,0),src['parts'],tracks,limits,face))
    assert not fit['trace_conflicts']
    for key in ('court','body','pad_margin','label_to_court','rim_to_c14_body','rim_to_c14_box_at_050'):
        assert fit[key]==translation[key],key
    models={}
    for n,(dx,dy) in BODIES.items():
        a,b=src['parts'][n]['pads']
        models[n]=delta([-dx/2,-dy/2,dx/2,dy/2],((a[2]+b[2])/2,(a[3]+b[3])/2))
    for n in ('C10','R16','R18'):models[n]=sh.box(*centered['centered_maximum_boxes'][n])
    openings={}
    for x,y,r in src['edge_circles']:
        ref=next(k for k,row in centered['openings'].items() if row['xy']==[x,y] and row['radius']==r)
        item=aperture([x,y],r,board.copper_layers,features,face,models)
        assert item['budgets']['0.5']['meets_copper_and_box'] and item['budgets']['0.5']['silk']>0
        openings[ref]=item
    assert len(openings)==2
    projection={n:segment_projection(features,prior,n,l) for n,l in
        [('COIL_CH','F.Cu'),('DR_TREBLE_TOP','F.Cu'),('DR_BASS_BOTTOM','In2.Cu')]}
    gaps=[]
    for a,b,l,minimum in [('DR_BASS_BOTTOM','R23.2','In2.Cu',5.5),('COIL_CH','C16.2','F.Cu',.25),
        ('DR_TREBLE_TOP','J1016.4','F.Cu',.25),('COIL_CH','DR_TREBLE_TOP','F.Cu',.25)]:
        actual=distance(features,a,b,l)
        assert actual>=minimum
        gaps.append(dict(pair=[a,b],layer=l,gap=actual,required=minimum,reserve=actual-minimum))
    paths=[geo,audit,source_record,HERE/'evidence/centered.json',HERE/'evidence/sensitivity.json',
           HERE/'centered.py',HERE/'sensitivity.py',HERE/'wide.py',HERE/'face_read.py']
    return rounded(dict(subject=SUBJECT,units='mm',inputs={p.name:adapter.sha(p) for p in paths},
        checks=receipt['checks'],openings=openings,fit=fit,legend_boxes=len(face['marks']),
        nearby={k:nearby(k,face,models) for k in receipt['moves']},changed_clearances=gaps,
        projection=projection,hardware_verified=False,release=False))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path,default=SOURCE)
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    result=run(args.source)
    if args.write:
        OUT.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert result==adapter.read(OUT)
    print('wide.py • Both 0.50 mm screens pass. Trace projections compared on In1 and In4.')
