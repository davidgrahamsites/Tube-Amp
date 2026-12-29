"""One Power control-net comparison in memory. Do not write KiCad source or route files."""
from uuid import NAMESPACE_DNS,uuid5
from shapely import Point,LineString
import re
from board import F,B,Shape
from hops import obstacles
from native import RECORD

NET='DB_CH'
VIA=(284.25,13.75)
BACK=[(273.5,8.125),(279.125,13.75),VIA,(295.75,25.25),(309.75,25.25)]
TAP=[VIA,(284.75,14.25),(285.625,14.25)]


def routes():
    items=[]
    for face,points in ((B,BACK),(F,TAP)):
        for p,q in zip(points,points[1:]):
            x,y=[abs(a-b)for a,b in zip(p,q,strict=True)]
            assert min(x,y)==0 or abs(x-y)<1.e-6
            items.append(Shape(NET,face,LineString([p,q]),.15,f'{face}-{p}-{q}'))
    return [*items,Shape(NET,'*',Point(VIA),.475,'via')]


def draw(board):
    def f(m):return '' if '(net "DB_CH")'in m[0] else m[0]
    data=re.sub(RECORD,f,board,flags=re.S)
    assert board.count('\n\t(via\n')-data.count('\n\t(via\n')==2
    assert board.count('\n\t(segment\n')-data.count('\n\t(segment\n')==7
    result=[]
    for t in routes():
        identity=uuid5(NAMESPACE_DNS,'crossings-'+t.name)
        if t.layer=='*':
            msg=f'via (at {VIA[0]} {VIA[1]}) (size 0.95) (drill 0.4) (layers "F.Cu" "B.Cu")'
        else:
            (x,y),(a,b)=t.core.coords
            msg=f'segment (start {x} {y}) (end {a} {b}) (width 0.3) (layer "{t.layer}")'
        result.append(f'\n\t({msg} (net "{NET}") (uuid "{identity}"))')
    return data.replace('\n\t(segment\n',''.join(result)+'\n\t(segment\n',1)


def distances(d,items):
    distances=[]
    clock=[]
    pads={o.name:o for o in d.pads if o.net==NET}
    conditions={}
    for t in items:
        group=[(u,d.gap(t.net,u.net,u.layer in (F,B,'*')))for u in d.tracks+d.pads+d.vias
               if u.net!=NET]if t.layer=='*'else list(obstacles(d,NET,t.layer))
        for q,gap in group:
            x=t.edge(q)
            distances.append((x-gap,q.net,x,gap))
            if t.layer in (B,'*') and q.net=='CLK_CH':clock.append(x)
    for key,p in pads.items():
        conditions[key]=any(t.edge(p)<0 for t in items if t.layer!='*' and p.layer in (t.layer,'*'))
    delta,other,edge,gap=min(distances)
    return dict(trace_mm=round(sum(t.core.length for t in items),6),vias=sum(t.layer=='*'for t in items),
                clearance_reserve_mm=round(delta,6),closest=other,edge_mm=round(edge,6),floor_mm=gap,
                clock_gap_mm=round(min(clock),6),contact=conditions)


def check(d):
    old=[t for t in d.tracks+d.vias if t.net==NET]
    projected=[Shape(t.net,B,t.core,t.radius,t.name)for t in old if t.layer!='*']
    current=distances(d,old)
    failed=distances(d,projected)
    test=distances(d,routes())
    assert all(current['contact'].values())and all(test['contact'].values())
    assert not failed['contact']['R304.1']
    assert min(test['clearance_reserve_mm'],current['clearance_reserve_mm'])>=0
    return dict(current=current,projection=failed,one_via=test,via_mm=list(VIA),back_mm=list(map(list,BACK)),front_mm=list(map(list,TAP)))
