"""Rebuild every wrap from its saved center and verify occupied intervals."""
import numpy as np
from curves import half,lengths,bends
from shape_check import returns
from walls import objects,support
from numpy.linalg import norm


def refine(row):
    c=half(row['c'])
    lo,hi=lengths(c)
    assert len(c)==2*len(row['lo']) and hi.max()<.28
    assert lo.sum()+1e-6>=row['lo'].sum() and hi.sum()<=row['hi'].sum()+1e-6
    result=dict(row,c=c,lo=lo,hi=hi)
    if 'need'in row:
        result['bound']=bends(c,row['need'])
        assert result['bound']>=row['need']
    return result


def mark(r,w,tolerance):
    """Overestimate each axial interval by including the two end spans."""
    t,wid=w['radial_mm'],w['width_mm']
    assert t==.160 and wid==7. and t>=2*.080
    assert 2*tolerance+5.<=wid
    lo,hi=(np.r_[0.,r[axis].cumsum()] for axis in ('lo','hi'))
    index=np.array(w['indices'],dtype=int)
    assert len(index)==len(w['stations_mm'])==len(w['along_mm'])
    assert np.all(np.diff(index)>0) and np.all((index>0)&(index<len(r['c'])))
    rc=np.zeros(len(r['c']))
    for j,pt,pos in zip(index,w['stations_mm'],w['along_mm'],strict=True):
        assert norm(r['c'][j,0]-pt)<1e-7 and abs(hi[j]-pos)<1e-6
        assert lo[j]>=10. and lo[-1]-lo[j]>=10.
        # Use the chord length for both edges, never the long polygon.
        first=np.searchsorted(lo,lo[j]-wid/2,side='right')-1
        last=np.searchsorted(lo,lo[j]+wid/2,side='left')
        assert 0<=first<j<last<len(lo)
        rc[first:last]=t
    assert np.all(np.diff(lo[index])>=wid+1.-1e-8)
    pitch=np.max(np.diff(hi[np.r_[0,index,len(hi)-1]]))
    assert abs(pitch-w['max_step_mm'])<1e-6
    assert pitch+2*tolerance<75.
    return rc,pitch+2*tolerance


def body_check(row,add,obs,size):
    if not np.any(add):
        return None
    # No allowance for contact with a terminal or with the cable's own host.
    # Apply the full wrap profile on both halves of each affected span.
    assert min(add)>=0 and max(add) in (.160,.285)
    c=row['c'][add>0]
    r=row['r']+max(add)
    low,high=c.min(axis=(0,1)),c.max(axis=(0,1))
    closest=(min(low.min(),(size-high).min())-r,'wall')
    for name,b,rho in obs:
        apart=np.maximum(low-b[3:],b[:3]-high)-np.array([rho,0.,rho])
        if np.max(apart)>r+min(closest[0],10.):continue
        gap=support(c,b,rho)-r
        closest=min(closest,(gap,name))
    assert closest[0]>0,(row['key'],closest)
    returns(dict(row,r=r))
    return float(min(10.,closest[0])),closest[1]


def verify(cfg,p,t,rows,band):
    f=band['full']
    assert f['strip_width_mm']==5. and f['center_error_mm']==1. and f['spacing_limit_mm']==75.
    assert set(f['routes'])=={u['key']for u in rows[:144]}
    obs=list(objects(cfg,p,t))
    extras=[]
    dense=[]
    limits={}
    count=0
    for i,r in enumerate(rows):
        v=refine(r)
        dense.append(v)
        k=r['key']
        if i<144:
            w=f['routes'][k]
            a,span=mark(r,w,f['center_error_mm'])
            count+=len(w['indices'])
            clearance=body_check(v,a.repeat(2),obs,np.array(p['size']))
            if clearance is not None:assert clearance[0]>f['station_reserve_mm']
            limits[k]=dict(count=len(w['indices']),space_mm=clearance,span_bound_mm=span)
        else:
            a=np.zeros(len(r['c']))
        extras.append(a)
    assert count==f['bands']
    return dense,np.concatenate(extras),limits
