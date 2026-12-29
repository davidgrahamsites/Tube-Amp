"""Project a routed centerline to the adjacent signal reference. Report the longest continuous gaps."""
from collections import defaultdict
from math import dist
from shapely import LineString, Point, union_all, line_merge, get_parts

def projections(b,plates):
    refs=list(plates)
    result=[]
    stack={layer.name:layer.z_mm for layer in b.stackup.copper}
    for t in b.tracks:
        if t.net=='GND':continue
        # A non-ground route on the ground layer itself has no such backing.
        key=min(refs,key=lambda k:abs(stack[k]-stack[t.layer]))
        result.append((t.net,t.layer,key,LineString([t.start,t.end])))
    return result

def project(b,plate):
    groups=defaultdict(list)
    for net,layer,key,line in projections(b,plate):
        groups[(net,layer,key)].append(line)
    for (net,layer,key),lines in sorted(groups.items()):
        joined=union_all(lines)
        gap=line_merge(joined.difference(plate[key]))
        missing=[g for g in get_parts(gap)if g.length>1e-7]
        worst=max(missing,key=lambda m:m.length,default=None)
        coincident=key==layer
        adjacent=abs(b.copper_layers.index(key)-b.copper_layers.index(layer))==1
        yield dict(coincident=coincident,adjacent=adjacent,net=net,layer=layer,reference=key,runs=len(lines),length=joined.length,
            missing=gap.length,worst=0 if worst is None else worst.length,
            span=list(worst.coords)if worst is not None else None)
