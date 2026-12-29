"""Read only the T05-B copper. Test rectangular PTFR land envelopes at fixed part origins."""
from collections import namedtuple
from math import isclose
import sexpdata
from shapely.geometry import box, Point, LineString

PTFR = ("R3","R4","R6","R10","R13","R15")
PATTERNS = {"minimum": (2.8,1.,.8), "gap85": (2.8,1.,.85), "nominal": (3.,1.2,1.)}
Shape = namedtuple("Shape","label net core radius")


def children(node, key):
    return (x for x in node if isinstance(x,list) and str(x[0]) == key)


def get(node, key):
    return next(children(node,key),[None])[1:]


def local(origin, dx, dy):
    x,y,a = origin
    return [(x+dx,y+dy),(x+dy,y-dx),(x-dx,y-dy),(x-dy,y+dx)][a//90%4]


def pad(x,y,angle,w,h,r=0.):
    assert angle%90==0 and 2*r<=min(w,h)
    if angle%180:
        w,h = h,w
    d,e = w/2-r,h/2-r
    return Point(x,y) if not (d or e) else box(x-d,y-e,x+d,y+e)


def geometry(pcb):
    # No front pours, curves or custom pad shapes in this board.
    assert all(get(z,"layer") in (["B.Cu"],["In1.Cu"],["In2.Cu"]) for z in children(pcb,"zone"))
    assert not list(children(pcb,"arc"))
    fixed,holes,parts = [],[],{}
    for fp in children(pcb,"footprint"):
        ref = next(v[2] for v in children(fp,"property") if v[1]=="Reference")
        origin = (get(fp,"at")+[0])[:3]
        assert origin[2]%90==0 and get(fp,"layer")==["F.Cu"]
        for p in children(fp,"pad"):
            if not set(get(p,"layers")) & {"F.Cu","*.Cu"}:
                continue
            u,v,a = (get(p,"at")+[0])[:3]
            x,y = local(origin,u,v)
            net = (get(p,"net")+[""])[0].split("/")[-1]
            w,h = get(p,"size")
            shape = str(p[3])
            assert shape in ("rect","circle","roundrect")
            r = {"rect":0.,"circle":w/2,"roundrect":min(w,h)*(get(p,"roundrect_rratio")+[0])[0]}[shape]
            label = ref+"."+p[1]
            if get(p,"drill"):
                holes.append(Shape(label,net,Point(x,y),get(p,"drill")[0]/2))
            if ref in PTFR:
                assert fp[1]=="Resistor_SMD:R_0603_1608Metric"
                assert (w,h,r,v)==(.8,.95,.2,0.) and u=={"1":-.825,"2":.825}[p[1]]
                parts.setdefault(ref,dict(origin=origin,nets={} ))["nets"][p[1]]=net
            else:
                fixed.append(Shape(label,net,pad(x,y,a,w,h,r),r))
    assert set(parts)==set(PTFR)
    for kind in ("via","segment"):
        for s in children(pcb,kind):
            net = get(s,"net")[0].split("/")[-1]
            if kind=="via":
                x,y = get(s,"at")
                pos = Point(x,y)
                radius = get(s,"size")[0]/2
                holes.append(Shape(f"via {x:g},{y:g}",net,pos,get(s,"drill")[0]/2))
            else:
                assert get(s,"layer")==["F.Cu"]
                x,y = get(s,"start")
                pos = LineString([(x,y),get(s,"end")])
                radius = get(s,"width")[0]/2
            fixed.append(Shape(f"{kind} {x:g},{y:g}",net,pos,radius))
    assert len(holes)==89
    return parts,fixed,holes


def trial(parts,abc):
    span,width,gap = abc
    length = (span-gap)/2
    offset = (span+gap)/4
    assert isclose(2*offset+length,span) and isclose(2*offset-length,gap)
    pads = []
    for ref in PTFR:
        for k,sign in [("1",-1),("2",1)]:
            origin=parts[ref]["origin"]
            xy = local(origin,sign*offset,0)
            net=parts[ref]["nets"][k]
            pads.append(Shape(ref+"."+k,net,pad(*xy,origin[2],length,width),0))
    return pads


def nearest(candidates):
    distance,label,net,pin = min(candidates)
    return dict(mm=round(distance,6),obstacle=label,net=net,pin=pin)


def outlines(board):
    # Bound non-target courtyards and silk shapes. Text needs a native rerun.
    silk,others = [],{}
    for fp in children(board,"footprint"):
        ref = next(v[2] for v in children(fp,"property") if v[1]=="Reference")
        origin = (get(fp,"at")+[0])[:3]
        points=[]
        for kind in ("fp_line","fp_rect","fp_circle","fp_poly"):
            for elem in children(fp,kind):
                layer=get(elem,"layer")[0]
                if layer not in ("F.CrtYd","F.SilkS"):
                    continue
                if kind=="fp_circle":
                    center=Point(local(origin,*get(elem,"center")))
                    radius=center.distance(Point(local(origin,*get(elem,"end"))))
                    geom=center
                elif kind=="fp_poly":
                    geom=LineString([local(origin,*q[1:]) for q in children(get(elem,"pts"),"xy")]).envelope
                    radius=0.
                else:
                    ends=[local(origin,*get(elem,k)) for k in ("start","end")]
                    geom=LineString(ends)
                    radius=0.
                if layer=="F.CrtYd":
                    x0,y0,x1,y1=geom.bounds
                    points.extend([(x0-radius,y0-radius),(x1+radius,y1+radius)])
                else:
                    r=get(get(elem,"stroke"),"width")[0]/2
                    silk.append(Shape(ref,"silk",geom,r+radius))
        assert points
        other=LineString(points).envelope
        if ref in PTFR:
            w,h=2.96,1.46
            assert other.equals_exact(pad(*origin,w,h).envelope,1e-6,normalize=True)
        else:
            others[ref]=other
    return silk,others


def margins(parts,abc,silk,others,rows):
    a,b,c=abc
    tested=trial(parts,abc)
    courts={**others,**{ref:pad(*parts[ref]["origin"],a+.50,b+.50) for ref in PTFR}}
    for ref in PTFR:
        test=[p for p in tested if p.label.startswith(ref+".")]
        rows[ref]["silk_lines"]=nearest((p.core.distance(z.core)-z.radius,z.label,z.net,p.label)
                                          for p in test for z in silk)
        d,s=min((courts[ref].distance(z),name) for name,z in courts.items() if name!=ref)
        rows[ref]["courtyard_box"]=dict(mm=round(d,6),ref=s)


def check(raw,project):
    board=sexpdata.loads(raw)
    rules=project["board"]["design_settings"]["rules"]
    assert all(v["clearance"]==.2 for v in project["net_settings"]["classes"])
    assert [rules[s] for s in ("min_clearance","min_hole_clearance","min_silk_clearance")]==[.2,.245,.1]
    parts,fixed,holes=geometry(board)
    silk,others=outlines(board)
    results={}
    for pattern,abc in PATTERNS.items():
        tested = trial(parts,abc)
        rows={}
        for ref in PTFR:
            selected=[p for p in tested if p.label.startswith(ref+".")]
            def distances(items,allow_same=False):
                for p in selected:
                    for s in items:
                        if allow_same or p.net!=s.net:
                            yield p.core.distance(s.core)-s.radius,s.label,s.net,p.label
            exterior=fixed+[p for p in tested if p not in selected]
            rows[ref]=dict(copper=nearest(distances(fixed+tested)),exterior=nearest(distances(exterior)),
                           drill=nearest(distances(holes)),any_drill=nearest(distances(holes,True)))
        margins(parts,abc,silk,others,rows)
        results[pattern]=rows
    return dict(positions=parts,trial_mm=results)
