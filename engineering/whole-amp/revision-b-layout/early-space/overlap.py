"""Compare direct conductor projections in the unmodified LoopViz board geometry."""
from collections import defaultdict
from shapely import STRtree
from shapely.ops import unary_union
from panel import LAYERS,KEYS


def solids(parts):
    groups={layer:defaultdict(list) for layer in LAYERS}
    for obj in parts:
        for layer in obj.layers:
            groups[layer][obj.net or 'NC.'+obj.where].append(obj.outline)
    result=[]
    for layer in LAYERS:
        names=sorted(groups[layer])
        merged=[unary_union(groups[layer][name])for name in names]
        result.append((names,merged,STRtree(merged)))
    return result


def exposed(intersection,tiers,stack):
    prop=intersection
    for at in tiers:
        _,bodies,index=stack[at]
        for k in sorted(index.query(prop,predicate='intersects')):
            prop=prop.difference(bodies[k])
            if prop.area<1e-9:return 0.
    return prop.area


def faces(board,parts):
    # Include both plate networks and HREF over their full board extents.
    stack=solids(parts)
    gaps=[d.thickness_mm for d in board.stackup.dielectrics]
    thickness=[d.thickness_mm for d in board.stackup.copper]
    answer=[]
    error=0.
    for i,(above,upper,_) in enumerate(stack):
        for j in range(i+1,len(stack)):
            below,lower,index=stack[j]
            gap=sum(gaps[i:j])+sum(thickness[i+1:j])
            for net,s in zip(above,upper,strict=True):
                for k in sorted(index.query(s,predicate='intersects')):
                    other=below[k]
                    if other==net or not {net,other}.intersection(KEYS):continue
                    both=s.intersection(lower[k])
                    if both.area<=1e-7:continue
                    a=exposed(both,range(i+1,j),stack)
                    b=exposed(both,range(j-1,i,-1),stack)
                    error=max(error,abs(a-b))
                    assert error<1.e-6
                    answer.append(dict(top=net,upper=LAYERS[i],base=other,lower=LAYERS[j],
                                adjacent=j==i+1,area_mm2=round(both.area,7),visible_mm2=round(a,7),
                                gap_mm=round(gap,6),extents_mm=[round(x,4) for x in both.bounds]))
    return dict(nets=KEYS,view_error_mm2=error,pairs=answer)


def changes(old,new):
    def group(data):
        return {(x['upper'],x['top'],x['lower'],x['base']):x for x in data['pairs']}
    a,b=group(old),group(new)
    out=[]
    for key in sorted(set(a)|set(b)):
        start,end=a.get(key,{}),b.get(key,{})
        diff=end.get('visible_mm2',0)-start.get('visible_mm2',0)
        plan=end.get('area_mm2',0)-start.get('area_mm2',0)
        if max(abs(plan),abs(diff))>1.e-6:
            out.append(dict(pair=key,gap_mm=(start or end)['gap_mm'],
                before_visible_mm2=start.get('visible_mm2',0),after_visible_mm2=end.get('visible_mm2',0),
                delta_visible_mm2=round(diff,7),delta_area_mm2=round(plan,7)))
    return out
