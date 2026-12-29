"""Measure the exact centered trial against the preceding Main film layout and Power."""
import argparse
import json
from math import pi,cos
from pathlib import Path
import re
import subprocess
import shapely as sh
from main_paths import adapter, ROOT, Obstacle
from check import rounded

HERE = Path(__file__).resolve().parent
OUT = HERE/'evidence/centered.json'
SOURCE = Path.home()/'Library/Caches/RenegadeEngineering/current/model/board'
KPY = Path('/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3')
EXPECTED = '90d03d2568bcf7835d53973fff4777e5dd72786807d3fdb926702aa3d55a391a'


def native(path,expected=EXPECTED):
    p=subprocess.run([str(KPY),'-B',str(HERE/'face_read.py'),str(path)],capture_output=True,text=True)
    if p.returncode or 'assert "' in p.stderr:
        raise RuntimeError((p.returncode,p.stderr))
    obj=json.loads(p.stdout)
    assert obj['hash']==expected and obj['kicad']=='10.0.6'
    return obj


def copper(board,settings):
    rules=settings['board']['design_settings']['rules']
    edge=rules['min_copper_edge_clearance']
    classes=settings['net_settings']
    widths={c['name']:max(edge,c['clearance']) for c in classes['classes']}
    gaps={e['pattern']:widths[e['netclass']] for e in classes['netclass_patterns']}
    assert edge==1. and not board.arcs and len(board.zones)==6
    for t in board.tracks:
        yield Obstacle(t.net,'trace',(t.layer,),sh.LineString([t.start,t.end]),t.width/2,gaps[t.net])
    for z in board.zones:
        for layer,geom in z.fills.items():
            assert geom.is_valid and geom.area>0
            yield Obstacle(z.net,'fill',(layer,),geom,0,gaps[z.net])
    for v in board.vias:
        yield Obstacle(v.net,'via',v.layers,sh.Point(v.x,v.y),v.diameter/2,gaps[v.net])
    for p in board.pads():
        if p.kind=='np_thru_hole':
            continue
        if p.shape=='circle':
            geom,r=sh.Point(p.x,p.y),p.size[0]/2
        else:
            geom,r=sh.box(*p.geom.bounds),0
        yield Obstacle(p.id,'pad',p.layers,geom,r,gaps.get(p.net,edge))


def bodies(parts, film, text):
    length,height,width=film['max_body_mm']
    shapes={}
    assert 'nominal6.3+/-0.5 x2.4+/-0.2mm' in text
    for ref in ('C10','C14','R16','R18'):
        row=parts[ref]
        if ref.startswith('C'):
            assert 'KP105J2J2002' in row['part']
            pitch,dx,dy=film['pitch_mm'],width,length
        else:
            assert 'Yageo_MFR50S_MF0207_P10.16' in row['part']
            pitch,dx,dy=10.16,2.6,6.8
        x,y,a=row['xya']
        if a==0:
            x+=pitch/2
            dx,dy=dy,dx
        else:
            assert a==90
            y-=pitch/2
        shapes[ref]=sh.box(x-dx/2,y-dy/2,x+dx/2,y+dy/2)
        assert sh.box(*row['court']).contains(shapes[ref])
    return shapes


def aperture(center,radius,layers,features,face,models):
    c=sh.Point(center)
    gaps=[(float(o.gap(c))-radius, o) for o in features]
    by_layer={}
    for layer in layers:
        a=[(g,o) for g,o in gaps if layer in o.layers]
        by_layer[layer]=dict(copper=min([g,o.name,o.kind] for g,o in a),
            trace=min([g,o.name] for g,o in a if o.kind=='trace'),
            required_margin=min([g-o.setback,o.name] for g,o in a))
    gap=min(g-o.setback for g,o in gaps)
    boxes=sorted([c.distance(sh.box(*v['court']))-radius,ref] for ref,v in face['refs'].items())
    ink={side:min([c.distance(sh.box(*box))-radius,owner,kind] for layer,kind,owner,box
                  in face['marks'] if layer.startswith(side+'.')) for side in ('F','B')}
    limits={}
    for error in (0,.25,.5):
        limits[str(error)]=dict(copper=gap-error,box=boxes[0][0]-error,
              silk=ink['F'][0]-error,meets_copper_and_box=min(gap,boxes[0][0])>=error)
    return dict(xy=center,radius=radius,layers=by_layer,boxes=boxes[:4],
        nearest_via=min(g for g,o in gaps if o.kind=='via'),silk=ink,
        model_gaps={ref:c.distance(shape)-radius for ref,shape in models.items()},
        header=next(x for x in boxes if x[1].startswith('J')),budgets=limits)


def nearby(ref,face,models):
    row=face['refs'][ref]
    c=sh.box(*row['court'])
    label=sh.box(*row['label'])
    others={n:sh.box(*k['court']) for n,k in face['refs'].items() if n!=ref}
    return dict(position=row['xya'],box=row['court'],label=row['label'],angle=row['text_angle'],
        nearest_box=min([c.distance(v),n] for n,v in others.items()),
        label_to_other=min([label.distance(v),n] for n,v in others.items()),
        label_to_own_body=label.distance(models[ref]),
        label_to_silk=min([label.distance(sh.box(*q)),n] for layer,t,n,q in face['marks']
               if layer.startswith('F.') and (n!=ref or t!='reference')))


def run(source):
    trial=source/'main-vent.kicad_pcb'
    old=source/'main-film.kicad_pcb'
    receipt=adapter.read(source/'main-vent.json')
    filmrec=adapter.read(source/'main-film.json')
    src=adapter.read(adapter.E/'main-vent-geometry.json')
    audit=adapter.read(adapter.E/'main-vent-audit.json')
    b1=adapter.read(HERE/'evidence/checks.json')
    assert adapter.sha(trial)==receipt['pcb']==src['pcb_hash']==audit['pcb_hash']==EXPECTED
    assert adapter.sha(old)==filmrec['pcb']==adapter.read(adapter.E/'drive-pairs-check.json')['candidate']['pcb']
    assert receipt['drive']==filmrec['schematic'] and receipt['checks']==audit['checks']
    assert adapter.sha(ROOT/'native/vent_cut.py')==receipt['inputs']['vent_cut.py']
    assert src['audit_hash']==adapter.sha(adapter.E/'main-vent-audit.json')
    assert adapter.sha(ROOT/'clearance/evidence/power-geometry.json')==b1['inputs']['clearance/evidence/power-geometry.json']
    assert adapter.sha(ROOT/'fit/trial.json')==b1['inputs']['fit/trial.json']
    key=adapter.pcb('main','.kicad_pro')
    assert adapter.sha(key)==receipt['inputs'][key.name]
    face=native(trial)
    records=face['refs']
    assert len(records)==140 and len([1 for _,k,_,_ in face['marks'] if k=='reference'])==140
    assert all(row['xya']==src['parts'][name]['origin'] and
               [round(v,5) for v in row['court']]==src['parts'][name]['box']
               for name,row in records.items())
    previous,board=[adapter.load_board(p) for p in (old,trial)]
    assert not previous.warnings and not board.warnings
    assert board.stackup.board_thickness_mm==1.6
    assert list(board.copper_layers)==src['layers'] and len(board.edge.interiors)==2
    assert len(board.tracks)==618 and len(board.vias)==13 and len(board.pads())==366
    coords={f.ref:[f.x,f.y,f.angle] for f in previous.footprints}
    assert set(coords)==set(records)
    moves={k:[coords[k],v['xya']] for k,v in records.items() if coords[k]!=v['xya']}
    assert set(moves)=={'C10','C14','R16'}
    same=lambda b:sorted((p.id,p.net,p.kind,p.size,p.drill) for p in b.pads())
    assert same(previous)==same(board)
    text=trial.read_text()
    cuts=re.findall(r'\(gr_circle\s+\(center ([-.\d]+) ([-.\d]+)\)\s+\(end ([-.\d]+) ([-.\d]+)\)',text)
    assert len(cuts)==2 and len(src['edge_circles'])==2
    actual=sorted([float(x),float(y),sh.Point(float(x),float(y)).distance(sh.Point(float(u),float(v)))]
                  for x,y,u,v in cuts)
    assert actual==sorted(src['edge_circles'])
    films=ROOT/'../../component-selection/footprints/film-verification.json'
    cap=next(t for t in adapter.read(films) if t['mpn']=='KP105J2J2002')
    models=bodies(records,cap,text)
    features=list(copper(board,adapter.read(key)))
    cases={}
    for name,(x,y,r) in zip(('C29','C30'),actual):
        assert [x,y]==b1['parts'][name]['board_xy']==receipt['centers'][name] and r==2.
        row=aperture([x,y],r,board.copper_layers,features,face,models)
        assert row['budgets']['0.25']['meets_copper_and_box']
        assert not row['budgets']['0.5']['meets_copper_and_box']
        cases[name]=row
    paths=[source/'main-vent.json',source/'main-film.json',ROOT/'native/vent_cut.py',
           HERE/'face_read.py',HERE/'centered.py',HERE/'evidence/checks.json',
           adapter.E/'main-vent-geometry.json',films,key]
    return rounded(dict(kicad=face['kicad'],loopviz=adapter.version(),
        inputs={p.name:adapter.sha(p) for p in paths},film=filmrec['pcb'],subject=EXPECTED,
        units='mm',markup_boxes=len(face['marks']),moves=moves,openings=cases,
        nearby={k:nearby(k,face,models) for k in moves},
        ceiling_over_max_film=b1['stack']['main_to_ceiling']-cap['max_body_mm'][1],
        centered_maximum_boxes={n:list(s.bounds) for n,s in models.items()},
        c14_label_intrusion_x=records['C14']['court'][2]-records['C14']['label'][0],
        c14_to_r23_y=records['C14']['court'][1]-records['R23']['court'][3],
        area_removed_polygon_mm2=previous.edge.area-board.edge.area,
        area_removed_circles_mm2=sum(pi*r*r for x,y,r in actual),
        sensitivity_050=dict(ideal_keepout_vertex_r=3.5/cos(pi/64),
          smaller_diameter=3.5,area_loss_pct=100*(1-(3.5/4)**2)),
        hardware_verified=False,release=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path,default=SOURCE)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    result=run(args.source)
    if args.write:
        OUT.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    assert result==adapter.read(OUT)
    print('centered.py • Both axes match. Both 0.25 mm screens pass and both 0.50 mm screens fail.')
