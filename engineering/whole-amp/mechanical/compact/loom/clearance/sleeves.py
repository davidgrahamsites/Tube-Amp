"""Find clear zones for additional jacket thickness. No anchor or material assumption."""
import numpy as np
from numpy.linalg import norm
from apart import analyze
from routes import LOOM
from walls import objects


def space(bounds,r,centers,c):
    # Each cubic lies in its control hull. Use the nearest tangent plane of
    # the enclosure as a lower bound. A buried center gets no clearance.
    b=bounds
    delta=centers-np.clip(centers,b[:3],b[3:])
    if r:
        factor=np.maximum(0.,1.-r/np.maximum(1.e-12,np.hypot(delta[:,0],delta[:,2])))
        delta[:,0]*=factor
        delta[:,2]*=factor
    dist=norm(delta,axis=1)
    unit=delta/np.maximum(1.e-12,dist[:,None])
    return dist+(np.einsum('ijk,ik->ij',c,unit)-np.einsum('ij,ij->i',centers,unit)[:,None]).min(axis=1)


def obstructions(cfg,p,terminal,rows,single=False,coupling=None):
    from audit import family
    groups=np.asarray([family(r)for r in rows])
    line=groups=='line'
    quiet,hot=groups=='quiet',groups=='hot'
    protect=(line[:,None]^line)|(quiet[:,None]&hot)|(hot[:,None]&quiet)
    near=analyze(rows,7.5,each=True,deduction=np.where(protect,5.,0.),share=not single,coupling=coupling)
    hardware=list(objects(cfg,p,terminal))
    result=[]
    for row,d in zip(rows,near):
        r,c=row['r'],row['c']
        mid=(c[:,0]+c[:,3])*.5
        body=np.minimum(c,np.array(p['size'])-c).min(axis=(1,2))
        lo,hi=mid.min(axis=0),mid.max(axis=0)
        for _,b,rho in hardware:
            widen=np.array([rho,0.,rho])
            if np.max(np.maximum(lo-b[3:],b[:3]-hi)-widen)>r+3.:continue
            np.minimum(body,space(b,rho,mid,c),out=body)
        result.append((body-r,d))
    return result


def zones(row,margin,t,width=3.,end=10.):
    # Each band follows the cable centerline. Use the shorter chord measure
    # to reserve width. Use the longer polygon measure to limit spacing.
    lower,upper=[np.r_[0.,row[k].cumsum()]for k in ('lo','hi')]
    bounds=np.flatnonzero(np.diff(np.r_[False,margin>t,False])).reshape(-1,2)
    a=lower[bounds[:,0]]+width/2
    b=lower[bounds[:,1]]-width/2
    allowed=np.maximum(a,end)<=np.minimum(b,lower[-1]-end)
    indices=[]
    for first,last in bounds[allowed]:
        left=max(lower[first]+width/2,end)
        right=min(lower[last]-width/2,lower[-1]-end)
        indices.extend(range(int(np.searchsorted(lower,left)),int(np.searchsorted(lower,right,side='right'))))
    return np.array(indices,dtype=int),lower,upper


def choose(row,margin,t,span,width=3.,end=10.):
    q,lo,hi=zones(row,margin,t,width,end)
    start=0
    points=[]
    while hi[-1]-hi[start]>span:
        i=np.searchsorted(hi[q],hi[start]+span,side='right')
        if i==0 or lo[q[i-1]]-lo[start]<width+1:
            return None
        start=int(q[i-1])
        points.append(start)
    return points


def schedule(rows,margin,t,span):
    positions={}
    failed=[]
    for row,allow in zip(rows[:144],margin):
        k=row['key']
        selected=choose(row,np.minimum(*allow),t,span)
        if selected is None:
            failed.append(k)
            continue
        coordinates=row['c'][selected,0].tolist()
        d=np.diff(np.r_[0.,row['hi'].cumsum()[[i-1 for i in selected]],sum(row['hi'])])
        assert max(d)<=span+.000001
        positions[k]=dict(stations=coordinates,max_step_mm=float(max(d)))
    return dict(passed=len(positions),missed=failed,total=sum(len(r['stations']) for r in positions.values()),
                radial_mm=t,max_span_mm=span,positions=positions)
