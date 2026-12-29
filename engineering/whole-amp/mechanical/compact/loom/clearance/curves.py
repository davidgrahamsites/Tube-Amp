"""Conservative cubic centerline and bend limits. Coordinates are millimeters."""
import numpy as np
from numpy.linalg import norm


def spline(nodes):
    p=np.asarray(nodes,dtype=float)
    assert len(p)>=3 and p.shape==(len(p),3) and np.isfinite(p).all()
    q=p.copy()
    q[1:-1]=(p[:-2]+4*p[1:-1]+p[2:])/6
    return np.stack((q[:-1],(2*p[:-1]+p[1:])/3,(p[:-1]+2*p[1:])/3,q[1:]),axis=1)


def half(c):
    a,b,d,e=c.transpose(1,0,2)
    f=(a+b)*.5
    g=(b+d)*.5
    h=(d+e)*.5
    i=(f+g)*.5
    j=(g+h)*.5
    k=(i+j)*.5
    return np.stack((a,f,i,k,k,j,h,e),axis=1).reshape(-1,4,3)


def lengths(c):
    return norm(c[:,3]-c[:,0],axis=1),norm(np.diff(c,axis=1),axis=2).sum(axis=1)


def contain(c,max_mm=.55):
    """Split long spans only. Keep starts, stops and their order intact."""
    for _ in range(15):
        lo,hi=lengths(c)
        big=hi>max_mm
        if not big.any():
            assert (lo>1.e-7).all() and (hi+1.e-10>=lo).all()
            return c,lo,hi
        out=np.empty((len(c)+big.sum(),4,3))
        last=np.arange(len(c))+big.cumsum()
        out[last[~big]]=c[~big]
        out[np.stack((last[big]-1,last[big]),axis=1).ravel()]=half(c[big])
        c=out
    raise ValueError('Long or degenerate span')


def radius(c):
    """Project velocity onto the chord. Bound |v x a| by the six corner products."""
    axis=c[:,3]-c[:,0]
    axis/=norm(axis,axis=1,keepdims=True)
    v=3*np.diff(c,axis=1)
    a=2*np.diff(v,axis=1)
    slow=np.einsum('ijk,ik->ij',v,axis).min(axis=1)
    fast=norm(np.cross(v[:,:,None],a[:,None]),axis=-1).max(axis=(1,2))
    return slow**3/np.maximum(fast,1.e-20)


def bends(c,need):
    bound=float('inf')
    for _ in range(8):
        r=radius(c)
        keep=r>=need*1.002
        if keep.any():
            bound=min(bound,float(r[keep].min()))
        if keep.all():
            return bound
        c=half(c[~keep])
    return min(bound,float(radius(c).min()))


def chord_limits(c):
    """The two inside Bernstein weights sum to at most 3/4."""
    a,b,d,e=c.transpose(1,0,2)
    h=np.maximum(norm(b-(2*a+e)/3,axis=1),norm(d-(a+2*e)/3,axis=1))
    return (a+e)/2,(a-e)/2,.75*h
