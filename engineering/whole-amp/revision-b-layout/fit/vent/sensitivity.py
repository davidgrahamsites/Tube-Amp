"""Compare translating four Main parts on the first centered trial. Leave every trace fixed."""
import argparse
from pathlib import Path
from math import cos,pi
from itertools import combinations
import shapely as sh
from centered import HERE, ROOT, SOURCE, EXPECTED, adapter, native, rounded
import json

OUT=HERE/'evidence/sensitivity.json'
GEOM=ROOT/'evidence/main-vent-geometry.json'
CFG=ROOT/'cad/main/Main_B.kicad_pro'
CASES={'as_drawn':(0,0,0),'equal':(-.50,-1.05,-.50),
       'staggered':(-.45,-.90,-1.05),'shorter':(-.30,-.90,-.90)}
# Body rectangles on the component side. C14/C16/C17 use maximum catalog dimensions.
# R20/R23 are nominal. R19 is maximum. C15/C141/R144 use the F.Fab trial rectangles.
BODIES={'C14':(9.5,23.5),'C16':(5.5,13),'C17':(5.5,13),'C15':(4.5,13.5),
        'C141':(26.8,13.2),'R23':(6.3,2.5),'R20':(2.5,6.3),'R19':(2.6,6.8),'R144':(3.6,9.5)}


def delta(box,offset):
    return sh.box(*(c+offset[i%2] for i,c in enumerate(box)))


def pairs(boxes,moves):
    return sorted([x.distance(y),a,b] for (a,x),(b,y) in combinations(boxes.items(),2)
                  if a in moves or b in moves)


def check(offsets,parts,features,limits,face):
    dy,dx,other=offsets
    moves={'C14':(0,dy),'R23':(dx,other),'C16':(0,other),'R144':(0,other)}
    boxes={}
    bodies={}
    pads=[]
    for n,p in parts.items():
        x,y=moves.get(n,(0,0))
        boxes[n]=delta(p['box'],(x,y))
        if n in BODIES:
            a,b=p['pads']
            w,h=BODIES[n]
            center=(x+(a[2]+b[2])/2,y+(a[3]+b[3])/2)
            bodies[n]=delta([-w/2,-h/2,w/2,h/2],center)
            assert boxes[n].contains(bodies[n])
        for a,net,u,v,w,h,r,*rest in p['pads']:
            if not net: continue
            w,h=w/2-r,h/2-r
            shape=delta([-w,-h,w,h],(u+x,v+y)) if w*h>0 else sh.Point(u+x,v+y)
            if (w==0) != (h==0):
                shape=sh.LineString([(u+x-w,v+y-h),(u+x+w,v+y+h)])
            pads.append((n,n+'.'+a,net,shape,r))
    margin=[]
    for (a,n,net,x,r),(b,m,other,y,t) in combinations(pads,2):
        if (a in moves or b in moves) and net!=other:
            required=max(limits[net],limits[other])
            gap=x.distance(y)-r-t
            margin.append([gap-required,n,m,gap,required])
    tracks=[]
    for ref,name,net,shape,r in pads:
        if ref not in moves: continue
        for target,layer,path,width in features:
            if target==net:continue
            required=max(limits[net],limits[target])
            gap=shape.distance(path)-r-width
            if gap<required:
                tracks.append([gap-required,name,target,layer,list(path.coords),gap,required])
    marks=[(n,t,delta(b,moves.get(n,(0,0)))) for l,t,n,b in face['marks'] if l.startswith('F.')]
    close=min([a.distance(b),n,m] for n,t,a in marks if t=='reference' for m,b in boxes.items()
              if m!=n and (n in moves or m in moves))
    xy={n:[a+b for a,b in zip(parts[n]['origin'],v)] for n,v in moves.items()}
    center=sh.Point(211.53,61.50126)
    return dict(xy=xy,court=pairs(boxes,moves)[:8],body=pairs(bodies,moves)[:4],
                pad_margin=min(margin),label_to_court=close,trace_conflicts=sorted(tracks),
                rim_to_c14_body=center.distance(bodies['C14'])-2,
                rim_to_c14_box_at_050=center.distance(boxes['C14'])-2.5)


def run(source):
    trial=source/'main-vent.kicad_pcb'
    subject=adapter.read(HERE/'evidence/centered.json')
    geometry=adapter.read(GEOM)
    assert geometry['pcb_hash']==subject['subject']==adapter.sha(trial)==EXPECTED
    for p in (GEOM,CFG):assert adapter.sha(p)==subject['inputs'][p.name]
    settings=adapter.read(CFG)['net_settings']
    classes={c['name']:c['clearance'] for c in settings['classes']}
    limits={c['pattern']:classes[c['netclass']] for c in settings['netclass_patterns']}
    assert limits['DR_FEED']==limits['DR_TONE']==5.5
    face=native(trial)
    board=adapter.load_board(trial)
    tracks=[(t.net,t.layer,sh.LineString([t.start,t.end]),t.width/2) for t in board.tracks]
    assert len(tracks)==618 and not board.arcs
    cases={k:check(v,geometry['parts'],tracks,limits,face) for k,v in CASES.items()}
    assert not cases['as_drawn']['trace_conflicts'] and cases['equal']['pad_margin'][0]<0
    for k in ('staggered','shorter'):
        assert cases[k]['pad_margin'][0]>.11 and cases[k]['rim_to_c14_box_at_050']>.1
        assert cases[k]['court'][0][0]>.109 and len(cases[k]['trace_conflicts'])==3
    return rounded(dict(units='mm',subject=EXPECTED,box_dimensions=BODIES,cases=cases,
        ideal_fill_reserve_at_050=3.65*cos(pi/64)-2.5-1,release=False,hardware_verified=False))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path,default=SOURCE)
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    result=run(args.source)
    if args.write:
        OUT.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert result==adapter.read(OUT)
    print('sensitivity.py • Checked four translations and conflicts against the existing traces.')
