"""Signed clearance in an axis-aligned envelope model. Units are millimeters."""
from math import hypot,isclose
from itertools import combinations


def block(lo,size):
    assert len(lo)==len(size)==3 and min(size)>0
    return tuple(lo)+tuple(a+b for a,b in zip(lo,size))


def offset(b,xyz):
    return tuple(x+y for x,y in zip(b,tuple(xyz)*2,strict=True))


def expand(b,m):
    return tuple(x-m if i<3 else x+m for i,x in enumerate(b))


def signed(*g):
    # With penetration return the shortest separating translation along any axis.
    return hypot(*(max(x,0) for x in g)) if max(g)>0 else max(g)


def span(a,b,c,d):
    return max(a-d,c-b)


def boxes(a,b):
    return signed(*(span(a[i],a[i+3],b[i],b[i+3]) for i in range(3)))


def radial(a,x,z,r):
    dx=max(a[0]-x,0,x-a[3])
    dz=max(a[2]-z,0,z-a[5])
    if dx or dz:return hypot(dx,dz)-r
    return -r-min(x-a[0],a[3]-x,z-a[2],a[5]-z)


def speaker_gap(b,s):
    x,z,r,y0,y1=s
    return signed(radial(b,x,z,r),span(b[1],b[4],y0,y1))


def swept(a,dy):
    assert dy>=0
    q=list(a)
    q[4]+=dy
    return tuple(q)


def compare(parts,speaker):
    return {**{a+' / '+b:boxes(parts[a],parts[b]) for a,b in combinations(parts,2)},
            **{k+' / speaker':speaker_gap(v,speaker) for k,v in parts.items()}}


def check_math():
    i=block((0,0,0),(2,2,2))
    a=offset(i,(5,6,0))
    assert boxes(i,a)==boxes(a,i)==5
    assert boxes(i,i)==-2 and boxes(i,offset(i,(2,0,0)))==0
    assert boxes(expand(i,1),offset(i,(2,0,0)))==-1
    assert radial(i,5,6,2)==3 and radial(i,1,1,2)==-3
    assert isclose(speaker_gap(i,(5,6,2,6,8)),5)
    assert speaker_gap(i,(1,1,2,1,3))==-1
    assert speaker_gap(swept(i,12),(1,1,2,6,8))==-3
    assert speaker_gap(i,(0,2,2,1,3))==-1
    assert len(compare(dict(a=i,b=a),(5,6,2,6,8)))==3


if __name__=='__main__':check_math()
