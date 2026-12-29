"""Replace each existing via with a real board pad diameter. Test the pad before considering wire fit."""
from shapely import Point,box
from board import Shape,F,B,fields
from hops import conflicts

SAMPLE={'power':'C202','reverb':'C632'}


def endpoints(d,net,holes):
    donor=SAMPLE[d.tag]
    lead,=[r for r in d.xy['parts'][donor]['pads']if r[0]=='1']
    w,h,r,dx,dy=lead[4:9]
    assert (w,h,r,dx,dy)==(1.5,1.5,.75,.75,.75)
    keep=[(u,d.gap(net,u.net,u.layer in (F,B,'*')))for u in d.tracks+d.pads+d.vias if u.net!=net]
    smallest=min(w for part in d.xy['parts'].values() for pin,n,x,y,w,h,rr,dx,dy,_ in part['pads']
                 if n and dx>0 and dy>0 and abs(w-2*rr)+abs(h-2*rr)<1.e-6)
    tests=[]
    for v in holes:
        coord=v['at']
        trial=Shape(net,'*',Point(coord),r,'lead')
        hits=conflicts(trial,keep)
        diameter,limiting=min((2*(trial.core.distance(obj.core)-obj.radius-gap),obj.net)
                              for obj,gap in keep)
        assert diameter>=v['size'][0]-1.e-6
        parts=[k for k,p in d.xy['parts'].items()if trial.core.distance(box(*p['box']))<=r]
        tests.append(dict(center_mm=coord,initial_pad_mm=v['size'][0],initial_drill_mm=v['drill'][0],
                           upper_pad_mm=round(diameter,8),limited_by=limiting,
                           copper=hits,courtyards=sorted(parts)))
    assert len(tests)==2
    return dict(net=net,board=d.tag,source=donor+'.1',pad_mm=w,drill_mm=dx,checks=tests,
                pair_max_mm=min(x['upper_pad_mm']for x in tests),min_round_pad_mm=smallest)


def scan(boards,data):
    rows=[]
    for key,d in boards.items():
        if key not in SAMPLE:continue
        vias=list(fields(d.files[0].read_text(),'via'))
        for q in data[key]['hops']:
            if q['simple'] and q['grade']=='process' and q['transfer_to']==F:
                rows.append(endpoints(d,q['net'],[v for v in vias if v['net'][0]==q['net']]))
    return rows
