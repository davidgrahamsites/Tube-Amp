"""Bound surface routes around both slot centerlines. No credit for round tips."""
from shapely.geometry import Point
import panel as p

SLOTS=((10.50,34.40),(40.,53.))
SLOT_Y=72.70
RADIUS=.65


def projection(a,b,slots=SLOTS,y=SLOT_Y,reach=0.):
    # If bodies are on opposite sides, every continuous surface path crosses y at least once.
    # Minimize distances to the copper cores over each unblocked interval. No bend penalty.
    below=lambda z:z.core.bounds[1]-z.radius>=y
    above=lambda z:z.core.bounds[3]+z.radius<=y
    straight=a.distance(b)
    if not ((above(a)and below(b))or (above(b)and below(a))):
        return straight,None
    def length(x):
        at=Point(x,y)
        return a.core.distance(at)+b.core.distance(at)-a.radius-b.radius
    cuts=[(s-reach,t+reach) for s,t in slots]
    intervals=list(zip([0.]+[t for s,t in cuts],[s for s,t in cuts]+[398.],strict=True))
    def lowest(lo,hi):
        # Convex on a straight interval for points, line segments and rectangles.
        for _ in range(60):
            i=lo+(hi-lo)/3
            j=hi-(hi-lo)/3
            if length(i)<length(j):hi=j
            else:lo=i
        # A sum of distances is 2-Lipschitz. Subtract the bound for the finite search.
        mid=(lo+hi)/2
        return max(straight,length(mid)-(hi-lo)-1e-10),mid
    return min(lowest(lo,hi)for lo,hi in intervals)
