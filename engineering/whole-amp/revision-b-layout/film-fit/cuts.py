"""Read the finished internal contours. Check every slot and intercepted round-land pair."""
from math import hypot,dist
from itertools import combinations
from shapely.geometry import LineString,box,Polygon
import sexpdata as sx

from trial import objects,one,children
from place import gaps,r
from screen import surface

def review(raw,board):
    outlines=sorted((Polygon(q) for q in board.edge.interiors),key=lambda q:(q.centroid.y.__round__(3),q.centroid.x))
    assert len(outlines)==len(gaps())==17
    pads=[p for p in board.pads() if p.number]
    openings=[p for p in board.pads() if not p.number]
    walls={k:[]for k in range(1,18)}
    for src in objects(raw,'zone'):
        if 'Film slot ' not in src:continue
        n=sx.loads(src)
        k=int(one(n,'name')[1].split()[2])
        assert str(one(one(n,'keepout'),'copperpour')[1])=='not_allowed'
        poly=Polygon([p[1:]for p in children(one(one(n,'polygon'),'pts'),'xy')])
        walls[k].append((one(n,'layer')[1],poly))
    axes=[LineString([(x,y),(z,y)]) for x,z,y in gaps()]
    seen=[]
    for idx,((left,right,y),cut) in enumerate(zip(gaps(),outlines,strict=True),1):
        x,yc,z,w=cut.bounds
        assert max(abs(x-left+.65),abs(z-right-.65),abs(yc-y+.65),abs(w-y-.65))<.01
        line=LineString([(left,y),(right,y)])
        assert cut.hausdorff_distance(line.buffer(.65,quad_segs=96))<.01
        assert sorted(k for k,_ in walls[idx])==['In1.Cu','In6.Cu']
        assert all(k.contains(line.buffer(2.049))for _,k in walls[idx])
        closest_pad=min((line.distance(p.geom)-.65,p.ref+'.'+p.number)for p in pads)
        closest_trace=min((line.distance(p.geom)-.65,p.net,p.layer)for p in board.tracks)
        assert min(closest_pad[0],closest_trace[0])>=1.0
        web=min((line.distance(q)-1.30,i) for i,q in enumerate(axes,1) if idx!=i)
        npth=min((line.distance(p.geom)-.65,p.ref) for p in openings)
        assert min(web[0],npth[0])>0
        hits=[]
        around=[p for p in pads if p.ref.startswith('R') and line.distance(p.geom)<8]
        for p,q in combinations(around,2):
            if p.y>q.y:p,q=q,p
            if not (p.y<y-.65 and q.y>y+.65 and p.net!=q.net):continue
            if not (left<p.x<right and left<q.x<right):continue
            assert p.shape==q.shape=='circle'
            radius=(p.size[0]+q.size[0])/2
            gap=dist((p.x,p.y),(q.x,q.y))-radius
            target=surface(p.net,q.net)
            if gap>=target:continue
            bound=min(hypot(p.x-c,y-.65-p.y)+1.30+hypot(q.x-c,q.y-y-.65) for c in (left,right))-radius
            assert gap>=5.5 and bound>=target,(idx,p.ref,q.ref,gap,bound,target)
            hits.append(dict(first=p.ref+'.'+p.number,second=q.ref+'.'+q.number,
                              air=gap,required_surface=target,surface_lower=bound))
        assert hits,idx
        seen.append(dict(number=idx,ends=[[left,y],[right,y]],width=1.3,length=right-left+1.30,
                         closest_pad=closest_pad,closest_trace=closest_trace,nearest_slot=web,
                         nearest_unplated_opening=npth,guarded=hits))
    return dict(slots=seen,count=len(seen),pairs=sum(len(q['guarded'])for q in seen),
                min_air=min(z['air'] for q in seen for z in q['guarded']),
                min_surface_extra=min(z['surface_lower']-z['required_surface']for q in seen for z in q['guarded']),
                min_pad=min(q['closest_pad'][0]for q in seen),min_trace=min(q['closest_trace'][0] for q in seen),
                min_web=min(q['nearest_slot'][0] for q in seen),zone_reliefs=sum(len(k)for k in walls.values()))

