"""Read front placement boxes and mounting circles in the affected left-hand assembly."""
import re
from math import dist
from shapely.geometry import Point,box
from loopviz.io.kicad.sexpr import parse,child,children
from loopviz.geometry.shapes import place
import panel as p


def point(obj,key):
    return tuple(map(float,child(obj,key)[1:3]))


def local(path):
    out={}
    for raw in re.findall(r'\n\t\(footprint .+?\n\t\)',path.read_text(),re.S):
        h=parse(raw)
        x,y,*a=map(float,child(h,'at')[1:])
        if x>110 or y>90 or child(h,'layer')[1]!='F.Cu':continue
        ref=next(q[2]for q in children(h,'property')if q[1]=='Reference')
        entry=dict(name=h[1],x=x,y=y)
        for name,key in [('F.CrtYd','yard'),('F.Fab','body')]:
            shapes=[z for z in h if isinstance(z,list)and z[0] in ('fp_rect','fp_circle')
                      and child(z,'layer')[1]==name]
            if not shapes:
                assert name=='F.Fab'and ref in p.MOUNTS,ref
                continue
            assert len(shapes)==1,ref
            z=shapes[0]
            if z[0]=='fp_circle':
                center=point(z,'center')
                geom=Point(center)
                radius=dist(center,point(z,'end'))
                assert ref in p.MOUNTS and radius==3.45 and name=='F.CrtYd'
            else:
                geom=box(*point(z,'start'),*point(z,'end'))
                radius=0.
            entry[key]=(place(geom,x,y,a[0] if a else 0.),radius)
        out[ref]=entry
    return out


def report(path):
    table=local(path)
    results={}
    for ref in (*p.REFS,'H1','H4'):
        if ref not in table:continue
        part=table[ref]
        case=dict(name=part['name'])
        for key in ('yard','body'):
            if key not in part:continue
            a,rad=part[key]
            pairs=[]
            for other,entry in table.items():
                if other==ref or key not in entry:continue
                b,r=entry[key]
                gap=a.distance(b)-rad-r
                pairs.append((gap,other))
            pairs.sort()
            case[key]=dict(bounds_mm=[round(n,5)for n in (a.buffer(rad)if rad else a).bounds],
                    near=[dict(ref=k,gap_mm=round(d,6))for d,k in pairs[:4]])
        results[ref]=case
    return dict(window='front centers X ≤ 110, Y ≤ 90 mm',records=len(table),components=results)
