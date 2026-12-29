"""Separate clearance beside components from the change between ground reference sheets."""
import math,re
from collections import Counter
from shapely import Point,LineString,get_parts,union_all
from sheet import L,lands,digest

def rules(name):
    p,=(L/'mated-review'/name).glob('*.kicad_dru')
    found={}
    for r in p.read_text().splitlines():
        if 'through air' not in r:continue
        gap,=re.findall(r'\(constraint clearance \(min ([\d.]+)mm\)',r)
        for net in set(re.findall(r"A.NetName == '([^']+)'",r)):
            assert net not in found
            found[net]=float(gap)
    return found,digest(p)

def holes(b,plates):
    return {k:v for k,v in lands(b).items()if v.drill and
            all(layer in v.layers and plate.intersection(v.geom).area>1e-5
                for layer,plate in plates.items())}

def changing(b,plates):
    stack={v.name:v.z_mm for v in b.stackup.copper}
    joins=holes(b,plates)
    def ref(layer):
        return min(plates,key=lambda n:abs(stack[n]-stack[layer]))
    def assignment(v):
        x,y=v.x,v.y
        return min((math.hypot(p.x-x,p.y-y),k)for k,p in joins.items())
    for v in b.vias:
        if v.net=='GND':continue
        layers=sorted(set(t.layer for t in b.tracks if t.net==v.net and t.geom.intersects(v.geom)))
        used=sorted(set(ref(l)for l in layers))
        if len(used)<2:continue
        d,via=assignment(v)
        yield dict(net=v.net,center=[v.x,v.y],layers=layers,sheets=used,near=via,distance=d,
                   barrel=[joins[via].x,joins[via].y])

def sheets(b,plates):
    data={}
    through=holes(b,plates)
    for layer,shape in plates.items():
        faces=sorted((p for p in get_parts(shape)if p.area>1.e-7),key=lambda p:-p.area)
        assert len(faces)==1
        core={}
        for w in (.2,.5):
            small=sorted((p for p in get_parts(shape.buffer(-w/2,quad_segs=12))if p.area>3),
                        key=lambda p:-p.area)
            core[str(w)]=[dict(area=p.area,box=p.bounds,
                anchors=[k for k,v in through.items()if p.intersects(v.geom)])for p in small[1:]]
        mixed=Counter(t.net for t in b.tracks if t.layer==layer and t.net!='GND')
        data[layer]=dict(continuous=len(faces)==1,area=shape.area,restrictions=core,mixed=mixed)
    return dict(layers=data,plated=len(through),ground_vias=sum(t.net=='GND'for t in b.vias))
