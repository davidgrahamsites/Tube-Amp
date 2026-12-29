"""Project centerlines onto the closest solid ground pours. Keep all gaps visible."""
from shapely import LineString,Polygon,union_all,get_parts
import re
from board import fields,F,B

NAME='DB_CH'
PAIR={F:'In1.Cu',B:'In6.Cu'}


def ground(text):
    shapes={p:[]for p in PAIR.values()}
    for z in re.findall(r'\n\t\(zone\n.*?\n\t\)',text,re.S):
        if '(net "GND")'not in z:continue
        for face,points in re.findall(r'\(filled_polygon\s+\(layer "([^"]+)"\).*?\(pts\s+(.*?)\n\t\t\t\)',z,re.S):
            xy=re.findall(r'\(xy (\S+) ([^\)]+)\)',points)
            assert len(xy)>2
            shapes[face].append(Polygon([(float(x),float(y))for x,y in xy]).buffer(0))
    assert all(shapes.values())
    return {face:union_all(parts)for face,parts in shapes.items()}


def project(text):
    output={}
    reference=ground(text)
    tracks=list(fields(text,'segment'))
    vias=list(fields(text,'via'))
    active=[v for v in vias if v['net'][0]==NAME]
    for side,layer in PAIR.items():
        nodes=[LineString([t['start'],t['end']])for t in tracks if t['net'][0]==NAME and t['layer'][0]==side]
        footprint=union_all(nodes)
        z=reference[layer]
        paths=footprint.difference(z)
        output[side]=dict(reference=layer,track_mm=round(footprint.length,6),
                  outside_mm=round(paths.length,6),area_mm2=round(z.area,6),
                  strips=[dict(mm=round(a.length,6),xy_mm=[list(p)for p in a.coords])for a in get_parts(paths)if a.length>0])
    return dict(faces=output,segments=len(tracks),vias=len(vias),active_vias=[p['at']for p in active])
