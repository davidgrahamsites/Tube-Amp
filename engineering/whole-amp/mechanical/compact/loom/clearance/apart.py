"""Bound the spacing between two entire swept circular jackets."""
import numpy as np
from numpy.linalg import norm
from scipy.spatial import cKDTree
from curves import chord_limits


def sq(a):
    return np.einsum('ij,ij->i',a,a)


def analyze(table,tolerance=5.,each=False,deduction=None,share=True,coupling=None,thick=None):
    # The search covers every pair that could miss the target. The two half
    # chords plus sag create a bounding sphere at each chord midpoint.
    count=len(table)
    radii=np.array([v['r'] for v in table])
    c=np.vstack([v['c'] for v in table])
    ids=np.repeat(np.arange(count),[len(v['c']) for v in table])
    center,h,sag=chord_limits(c)
    hh=sq(h)
    shape=radii[ids]
    if thick is not None:
        assert len(shape)==len(thick) and min(thick)>=0
        shape=shape+thick
    reach=np.sqrt(hh)+sag+shape
    assert min(reach)>0
    tree=cKDTree(center)
    gaps=np.full((count,count),tolerance,dtype=float)
    spans=np.full((len(c),),tolerance,dtype=float) if each else None
    # Process a few hundred spheres at a time to limit memory.
    global_limit=reach.max()+tolerance+1.e-7
    for a in range(0,len(center),750):
        b=min(len(center),a+750)
        ns=tree.query_ball_point(center[a:b],reach[a:b]+global_limit,return_sorted=False)
        i=np.repeat(np.arange(a,b),[len(x) for x in ns])
        j=np.concatenate(ns).astype(int)
        sel=ids[i]<ids[j]
        i,j=i[sel],j[sel]
        if len(i)==0:
            continue
        delta=center[i]-center[j]
        near=sq(delta)<(reach[i]+reach[j]+tolerance+.0000001)**2
        i,j,delta=i[near],j[near],delta[near]
        # All points of both chords are convex combinations of the four end
        # pairs. Their squared separation loses at most both variances.
        small=np.full(len(i),np.inf)
        for u in (-1,1):
            for v in (-1,1):
                np.minimum(small,sq(delta+u*h[i]+v*h[j]),out=small)
        bound=np.sqrt(np.maximum(0,small-hh[i]-hh[j]))-sag[i]-sag[j]
        gap=bound-shape[i]-shape[j]
        np.minimum.at(gaps,(ids[i],ids[j]),gap)
        if each:
            if deduction is not None:
                free=gap-deduction[ids[i],ids[j]]
                if coupling is not None:
                    keep=(free<1.00001)&(ids[j]<144)
                    if keep.any():coupling.append((i[keep],j[keep],free[keep]))
                # Only the 144 flexible groups carry new bands. Split
                # between two moving jackets. The fixed route has no added band.
                a_space=free/np.where(ids[j]<144,2.,1.) if share else free
                b_space=free/np.where(ids[i]<144,2.,1.) if share else free
            else:a_space=b_space=gap
            np.minimum.at(spans,i,a_space)
            np.minimum.at(spans,j,b_space)
    if each:return np.split(spans,np.flatnonzero(np.diff(ids))+1)
    return gaps
