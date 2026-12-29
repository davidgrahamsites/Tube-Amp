"""Bound a round wire bundle through straight and cubic Bezier spans."""
from math import dist, hypot, sqrt
from geometry import signed, grow, bounding,driver,flat_clearance, gap, closest, wall
import speaker


def mid(a,b):
    return [(x+y)/2 for x,y in zip(a,b)]


def vector(a,b):
    return [y-x for x,y in zip(a,b)]


def cross(a,b):
    return [a[(i+1)%3]*b[(i+2)%3]-a[(i+2)%3]*b[(i+1)%3] for i in range(3)]


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def length(p):
    return sum(dist(a,b)for a,b in zip(p,p[1:]))


def trace(c,limit):
    if length(c)<=limit:
        yield c
        return
    a,b,c,d=c
    e,f,g=mid(a,b),mid(b,c),mid(c,d)
    h,i=mid(e,f),mid(f,g)
    j=mid(h,i)
    yield from trace([a,e,h,j],limit)
    yield from trace([j,i,g,d],limit)


def curvature(c):
    # r = |v|^3 / |v x a|. Derivative control points bound the whole subcurve.
    direction=vector(c[0],c[-1])
    vel=[[3*q for q in vector(a,b)]for a,b in zip(c,c[1:])]
    acc=[[2*q for q in vector(a,b)]for a,b in zip(vel,vel[1:])]
    vmin=min(dot(v,direction)/hypot(*direction)for v in vel)
    assert vmin>0
    bound=max(hypot(*cross(v,a))for v in vel for a in acc)
    return vmin**3/bound if bound>1e-13 else 1.e9


def split(points,limit=.5):
    out=[]
    for i,row in enumerate(points):
        assert len(row) in (2,4)
        if i:
            prev=points[i-1]
            u,v=vector(prev[-2],prev[-1]),vector(row[0],row[1])
            assert prev[-1]==row[0] and dot(u,v)>0 and hypot(*cross(u,v))<1.e-5
        if len(row)==2:
            a,b=row
            d=vector(a,b)
            row=[a,[a[i]+d[i]/3 for i in range(3)],[b[i]-d[i]/3 for i in range(3)],b]
        out.extend(trace(row,limit))
    return out


def envelopes(points,resolution=.5):
    curve=split(points,resolution)
    return [bounding([pt+pt for pt in c])for c in curve],dict(
        radius_lower=min(curvature(c) for c in curve),
        length_min=sum(dist(c[0],c[3]) for c in curve),
        length_max=sum(length(c) for c in curve),count=len(curve),
        path=[c[0]for c in curve]+[curve[-1][-1]])


def clear(segments,radius,plan,spec,terminal,hosts):
    # A ball of radius r centered in each tiny hull covers the swept wire.
    # Allow 1 mm at equipment and 0.5 mm at the wire center.
    r=radius+.5
    obstacles={k:[grow(v)for v in shapes]for k,shapes in plan['pieces'].items()if k not in hosts}
    obstacles['rails']=plan['rails']
    obstacles['terminals']=[terminal]
    d=speaker.steps(spec)
    fix=speaker.fixings(spec)
    chord=2*spec['bolt_radius']*__import__('math').sin(__import__('math').radians(spec['angular_error_deg']/2))
    total=bounding(segments)
    def nearest(o):
        return min((gap(s,b)-r,i) for b in o for i,s in enumerate(segments))
    out={k:nearest(o) for k,o in obstacles.items() if any(gap(total,b)<r+35 for b in o)}
    out['speaker']=min((flat_clearance(s,spec['axis'],d)[0]-r,i)for i,s in enumerate(segments))
    out['adapter']=min((driver(s,spec['axis'],[160,0,2])-r,i)for i,s in enumerate(segments))
    for k,(pt,step)in fix.items():
        a=3+chord if k.startswith('Driver') else 3
        out[k]=min((driver(s,pt,step,a)-r,i)for i,s in enumerate(segments))
    out['wall']=min((wall(s,plan['size'])-r,i)for i,s in enumerate(segments))
    return {k:[v,segments[i][:3]]for k,(v,i)in sorted(out.items(),key=lambda item:item[1])}
