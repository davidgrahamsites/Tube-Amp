"""Measure conductor clearances, the two slot barriers and the six unplated mounting holes."""
from shapely import STRtree
from shapely.geometry import Point,LineString,Polygon
from shapely.ops import nearest_points
import panel as p
import slot_plan as slot

FACES={'F.Cu','B.Cu'}
HOT={'plates','bulk','mid','red','elevation'}


def short(n):
    return dict(net=n.net,feature=n.where,kind=n.kind)


def meet(a,b):
    return [list(x.coords[0])for x in nearest_points(a.core,b.core)]


def spacing(parts,classes,edge,slotted):
    tree=STRtree([s.outline for s in parts])
    active=[s for s in parts if s.net in p.KEYS]
    results={}
    challenged=[]
    # Only two proposed milled boundaries count. Existing connector grooves are outside the change.
    for key in list(p.REFS)+['B_PRE','B_EARLY','EARLY_A','EARLY_B','HREF']:
        if key in p.REFS:
            group=[q for q in active if q.where.startswith(key+'.')]
        else:
            group=[q for q in active if q.net==key and q.core.bounds[0]<=85 and q.core.bounds[1]<=80
                   and q.core.bounds[2]<115 and q.core.bounds[3]<85]
        if not group:continue
        closest_air,closest_surface,closest_edge,fixed=None,None,None,None
        for a in group:
            to_edge=a.core.distance(edge)-a.radius
            if not closest_edge or closest_edge['distance_mm']>to_edge:
                closest_edge=dict(a=short(a),distance_mm=to_edge)
            c=classes[a.net]
            for i in sorted(tree.query(a.outline,predicate='dwithin',distance=18.)):
                b=parts[i]
                if a.net==b.net or not set(a.layers).intersection(b.layers):continue
                rule=p.spacing.pair(c,classes.get(b.net,'process'))
                gap=a.distance(b)
                contact=list(l for l in p.LAYERS if l in a.layers and l in b.layers)
                row=dict(a=short(a),b=short(b),planes=contact,distance_mm=gap,need_mm=rule['air_mm'],
                         reserve_mm=gap-rule['air_mm'])
                if not closest_air or closest_air['reserve_mm']>row['reserve_mm']:
                    closest_air=dict(**row,centers_mm=meet(a,b))
                if b.kind!='fill' and (not fixed or fixed['reserve_mm']>row['reserve_mm']):
                    fixed=dict(**row,centers_mm=meet(a,b))
                if not FACES.intersection(contact):continue
                need=rule['surface_mm']
                bound,via=gap,None
                if gap<need and slotted and a.core.bounds[2]<90 and b.core.bounds[2]<90:
                    bound,via=slot.projection(a,b)
                face=dict(row,need_mm=need,minimum_path_mm=bound,via_x=via,reserve_mm=bound-need)
                if not closest_surface or closest_surface['reserve_mm']>face['reserve_mm']:
                    closest_surface=dict(**face,centers_mm=meet(a,b))
                if key in p.REFS and gap+1.e-8<need:
                    challenged.append(face)
        results[key]=dict(air=closest_air,non_plane=fixed,surface=closest_surface,edge=closest_edge)
    if any(s.net=='EARLY_A'for s in parts):
        # Include the two short interconnections, too.
        for k in p.PLATES[2:]:
            conductors=[v for v in parts if v.kind=='track'and v.net==k]
            assert len(conductors)==1
            a=conductors[0]
            for i in sorted(tree.query(a.outline,predicate='dwithin',distance=10.1)):
                b=parts[i]
                if a.net==b.net or not FACES.intersection(a.layers,b.layers):continue
                need=p.spacing.pair('plates',classes.get(b.net,'process'))['surface_mm']
                if a.distance(b)+1e-8>=need:continue
                bound,via=slot.projection(a,b) if slotted else (a.distance(b),None)
                challenged.append(dict(a=short(a),b=short(b),planes=['F.Cu'],distance_mm=a.distance(b),
                    need_mm=need,minimum_path_mm=bound,via_x=via,reserve_mm=bound-need))
    return dict(groups=results,flat_challenges=sorted(challenged,key=lambda d:d['reserve_mm']))


def mounts(board,parts,classes):
    top=[q for q in parts if FACES.intersection(q.layers)]
    out={}
    for hole in sorted(board.pads(),key=lambda x:x.ref):
        if hole.ref not in p.MOUNTS:continue
        assert hole.kind=='np_thru_hole' and hole.size==(3.2,3.2)
        center=Point(hole.x,hole.y)
        def best(items):
            d,_,item=min((center.distance(q.core)-q.radius,i,q)for i,q in enumerate(items))
            return dict(closest=short(item),center_mm=d,bore_edge_mm=d-1.6,
                        metal_3p2_mm=d-3.2,metal_3p45_mm=d-3.45,spare_over_8_mm=d-3.45-8.)
        margin=center.distance(Polygon(board.edge.exterior).boundary)-3.45
        out[hole.ref]=dict(x=hole.x,y=hole.y,high=best(q for q in top if classes.get(q.net)in HOT),
               disc_to_edge_mm=margin,any_surface=best(top),nearest_any_track=best(q for q in parts if q.kind!='fill'),
               nearest_fill=best(q for q in parts if q.kind=='fill'))
    assert len(out)==6
    return out


def grooves(parts):
    out=[]
    for start,end in slot.SLOTS:
        center=LineString([(start,slot.SLOT_Y),(end,slot.SLOT_Y)])
        def best(types):
            d,_,item=min((center.distance(q.core)-slot.RADIUS-q.radius,i,q)
                     for i,q in enumerate(parts) if q.kind in types)
            return dict(closest=short(item),layers=item.layers,distance_mm=d)
        out.append(dict(centers=[start,end],y=slot.SLOT_Y,r=slot.RADIUS,
            nearest_land=best(('pad','via')),nearest_track=best(('track',)),nearest_fill=best(('fill',))))
    return out
