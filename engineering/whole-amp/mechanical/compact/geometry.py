"""Millimeter clearances between an axis-aligned box and the cabinet or driver."""
from itertools import product
from math import hypot, sqrt, dist


def block(start, size):
    assert len(start) == len(size) == 3 and min(size) > 0
    return list(start) + [a + s for a, s in zip(start, size)]


def spans(q):
    return [q[i+3] - q[i] for i in range(3)]


def grow(q, a=1):
    return [x + (-a if i<3 else a) for i,x in enumerate(q)]


def offset(q, dx=0, dy=0, dz=0):
    return [x+d for x,d in zip(q,[dx,dy,dz]*2)]


def bounding(boxes):
    return [min(t) if i<3 else max(t) for i,t in enumerate(zip(*boxes))]


def signed(gaps):
    # Positive is physical separation. Negative is penetration on the easiest axis.
    if max(gaps) <= 0:
        return max(gaps)
    return hypot(*(max(0,d) for d in gaps))


def gap(a,b):
    return signed([max(a[i]-b[i+3],b[i]-a[i+3]) for i in range(3)])


def wall(q,size):
    return min(*q[:3],*(n-v for n,v in zip(size,q[3:])))


def inside(a,b,eps=1.e-7):
    return all(a[i] >= b[i]-eps and a[i+3] <= b[i+3]+eps for i in range(3))


def driver(q,axis,step,shift=3):
    """Move the axis anywhere inside a square. The driver axis runs along Y."""
    x,z = axis
    r,y0,y1 = step
    dx=max(0,q[0]-x-shift,x-q[3]-shift)
    dz=max(0,q[2]-z-shift,z-q[5]-shift)
    return signed([hypot(dx,dz)-r,max(q[1]-y1,y0-q[4])])


def flat_clearance(q,axis,steps,shift=3):
    return min((driver(q,axis,p,shift),i) for i,p in enumerate(steps))


def rear_sweep(q, run=165):
    return list(q[:4])+[q[4]+run,q[5]]


def orientation(origin, vectors, local):
    return [round(x+sum(local[j]*vectors[j][i] for j in range(3)),7) for i,x in enumerate(origin)]


def transform(origin, vectors, q):
    corners = [orientation(origin,vectors,v) for v in product(*zip(q[:3],q[3:]))]
    return bounding([p+p for p in corners])


def check_transform(vectors):
    i,j,k=vectors
    assert all(sum(abs(v) for v in axis)==1 for axis in vectors)
    assert [i[(n+1)%3]*j[(n+2)%3]-i[(n+2)%3]*j[(n+1)%3] for n in range(3)]==list(k)


def closest(records):
    return sorted(records.items(),key=lambda item:(item[1],item[0]))[0]
