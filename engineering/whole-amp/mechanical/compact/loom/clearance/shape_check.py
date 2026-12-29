"""Check distant points of one cable and the short contact at each end."""
from math import pi
import numpy as np
from scipy.spatial import cKDTree
from curves import chord_limits,contain


def returns(row):
    # Before half a turn the tangent stays forward relative to the chord.
    # Use the jacket radius for that test, well below the verified bend limit.
    c,r=row['c'],row['r']
    assert row['bound']>=row['need']>r
    mid,h,sag=chord_limits(c)
    half=np.linalg.norm(h,axis=1)
    reach=r+sag+half
    pairs=cKDTree(mid).query_pairs(2*float(max(reach))+1e-7,output_type='ndarray')
    i,j=pairs.T
    upper=np.r_[0.,row['hi'].cumsum()]
    far=upper[j+1]-upper[i]>=pi*r-1e-7
    if not far.any():return 0
    i,j=i[far],j[far]
    gap=np.linalg.norm(mid[i]-mid[j],axis=1)-reach[i]-reach[j]
    assert gap.min()>0,(row['key'],gap.min())
    return len(i)


def outward(row):
    # The host cutout is allowed only during the first r + 3 mm.
    checks=[]
    for sign,exit in zip((1,-1),row['sides']):
        c=row['c'][::sign,::sign]
        n=1+np.searchsorted(row['lo'][::sign].cumsum(),row['r']+3.)
        mesh,_,hi=contain(c[:n],.01)
        n=1+np.searchsorted(hi.cumsum(),row['r']+3.)
        pos=exit['side']*(mesh[:n,:,exit['axis']]-exit['point'][exit['axis']])
        assert pos.min()>-1e-6
        normal=np.diff(pos,axis=1)
        path=np.linalg.norm(np.diff(mesh[:n],axis=1),axis=2)
        checks.append((round(float(np.min(normal/path)),7),round(float(pos[-1,-1]),7)))
    return checks
