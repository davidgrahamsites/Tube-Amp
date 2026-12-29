"""Screen two-via paths in the saved boards. Reserve nearby copper and both signal returns."""
from collections import defaultdict
from shapely import Point, Polygon, box, union_all, get_parts, line_merge
from board import F,B,Shape


def obstacles(d,net,side=F):
    for obj in d.tracks+d.pads+d.vias:
        if obj.net!=net and obj.layer in (side,'*'):
            yield obj,d.gap(net,obj.net,True)


def conflicts(t,items):
    hits=[]
    for obj,gap in items:
        edge=t.edge(obj)
        if edge<gap-1.e-6:
            hits.append(dict(name=obj.name,net=obj.net,edge_mm=round(edge,6),required_mm=gap))
    return hits


def room(d,net,p,q,radius,extra,side):
    # Optimistic free space. Inscribed buffers enlarge the available region slightly.
    # Ignore bodies, planes and all obstacles other than pads, tracks, vias and edge.
    low,high=[min(a,b)-extra for a,b in zip(p,q)],[max(a,b)+extra for a,b in zip(p,q)]
    test=box(*low,*high).intersection(Polygon(d.xy['outline']).buffer(-1.-radius))
    blocks=[]
    for obj,gap in obstacles(d,net,side):
        offset=obj.radius+radius+gap-1.e-6
        if test.distance(obj.core)<=offset:blocks.append(obj.core.buffer(offset,quad_segs=32))
    for x,y,r in d.xy.get('edge_circles',[]):blocks.append(Point(x,y).buffer(r+1.+radius-1.e-6))
    region=test.difference(union_all(blocks))
    assert region.covers(Point(p)) and region.covers(Point(q))
    return any(part.covers(Point(p))and part.covers(Point(q))for part in get_parts(region))


def enumerate_hops(d):
    by_net=defaultdict(list)
    for v in d.vias:by_net[v.net].append(v)
    result=[]
    for net,pair in sorted(by_net.items()):
        if len(pair)!=2:continue
        a,b=sorted(v.core.coords[0]for v in pair)
        ts=[t for t in d.tracks if t.net==net]
        main=F
        for side in (F,B):
            traces=[t for t in ts if t.layer!=side]
            if not traces:continue
            if len({t.layer for t in traces})!=1:continue
            wire=line_merge(union_all([x.core for x in traces]))
            if any(part.covers(Point(a))and part.covers(Point(b)) for part in get_parts(wire)):
                main=side
                break
        span=[t for t in ts if t.layer!=main]
        simple=len({t.layer for t in span})==1
        for v in pair:
            simple&=all(any(t.core.distance(v.core)<1.e-6 for t in grp) for grp in ([t for t in ts if t.layer==main],span))
        if simple:
            wire=union_all([x.core for x in span])
            simple=any(part.covers(Point(a))and part.covers(Point(b))
                       for part in get_parts(line_merge(wire)))
            simple&=not any(p.net==net and p.layer=='*' and any(t.edge(p)<0 for t in span)for p in d.pads)
        row=dict(net=net,grade=d.level[net],xy_mm=[list(a),list(b)],pair_mm=round(Point(a).distance(Point(b)),6),
                 simple=simple,via_diameter_mm=[2*v.radius for v in pair])
        if simple:
            attached=sorted({o.name for o in d.pads if o.net==net and o.layer==span[0].layer
                    and any(t.edge(o)<0 for t in span)})
            row['left_behind']=attached
            items=list(obstacles(d,net,main))
            hits=[h for t in span for h in conflicts(t,items)]
            row.update(transfer_to=main,layer=span[0].layer,trace_mm=round(sum(t.core.length for t in span),6),
                       contact=sorted({h['net']for h in hits if h['edge_mm']<0}),
                       conflicts=sorted({h['net']for h in hits}),blockers=hits)
            if d.level[net]=='process':
                radius=max(t.radius for t in span)
                row['width_mm']=2*radius
                row['continuous_room']={str(mm):room(d,net,a,b,radius,mm,main) for mm in (2,5,10)}
        result.append(row)
    return sorted(result,key=lambda q:q['pair_mm'])
