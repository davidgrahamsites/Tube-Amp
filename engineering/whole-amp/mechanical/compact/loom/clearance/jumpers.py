"""Check the two short 12.6 V links above their own socket groups."""
import numpy as np
from routes import read,load,HERE
from surfaces import E
from walls import support,objects
from curves import contain,spline,bends
from band_check import mark
from shape_check import outward,returns
from audit import family
from apart import analyze


def local(key,v,diameter=5.,pitch=.29):
    points=np.array(v,dtype=float)
    ends=[]
    for xyz in (points[0],points[-1]):
        ends.append(dict(host=key,point=xyz.tolist(),port=key,axis=2,side=1,pins=[]))
    radius=diameter/2+.5
    need=max(diameter*2.5,diameter/2*3.6)
    c,lo,hi=contain(spline(points),pitch)
    return dict(key='heater'+key[1:],host=key,r=radius,need=need,
        bound=bends(c,need),sides=ends,group='heater',leads=2,c=c,lo=lo,hi=hi)


def swept(row,bounds,hardware):
    # Both ends leave the same terminal plane. Exclude only the first and
    # last radius + 3 mm when checking the group that carries these sockets.
    c,r=row['c'],row['r']
    host=row['host']
    short,_,length=contain(c,.005)
    mask=(length.cumsum()>r+3.)&(length[::-1].cumsum()[::-1]>r+3.)
    assert np.any(mask)
    margins=[(min(c.min(),(bounds-c).min())-r,'shell')]
    for name,b,rho in hardware:
        if name==host:assert abs(b[5]-214.42)<1e-6
        margins.append((support(short[mask]if name==host else c,b,rho)-r,name))
    return sorted((float(v),k)for v,k in margins)


def cross(small,rows,wraps):
    extras=[np.zeros(len(z['c']))for z in small]
    for i,r in enumerate(rows):
        if i<144:
            a,_=mark(r,wraps['routes'][r['key']],wraps['center_error_mm'])
        else:a=np.zeros(len(r['c']))
        extras.append(a)
    # Use exactly the original spans for the wraps. Compute the two local
    # contacts at higher resolution. The same body and motion limits apply.
    whole=small+rows
    gaps=analyze(whole,5.5,thick=np.concatenate(extras))
    out=[]
    for i,row in enumerate(small):
        close=sorted((float(gaps[i,j]),v['key'],family(v))
                  for j,v in enumerate(whole)if i<j)
        out.append(close)
    return out
