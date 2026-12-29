"""Assign one expanding profile at a time. Spend a shared gap only once."""
import numpy as np
from sleeves import obstructions,choose,zones

def network(cfg,p,t,rows):
    edges=[]
    margins=obstructions(cfg,p,t,rows,single=True,coupling=edges)
    flat=np.concatenate([np.minimum(*r) for r in margins])
    ends=np.r_[0,np.cumsum([len(r['lo'])for r in rows])]
    order=np.repeat(np.arange(len(rows)),np.diff(ends))
    i,j,d=(np.concatenate(r)for r in zip(*edges))
    src,dst,clear=np.r_[i,j],np.r_[j,i],np.r_[d,d]
    k=np.argsort(order[src])
    a=np.searchsorted(order[src[k]],np.arange(145))
    links=[]
    for n in range(144):
        u=k[a[n]:a[n+1]]
        links.append((src[u]-ends[n],dst[u],clear[u]))
    return flat,ends,links


def candidate(r,v,profile,distance):
    t,w=profile
    # Prefer a little unused clearance and more room between bands.
    q=choose(r,v,t,distance,w)
    if q is None:return None
    for extra in (.10,.05,.025,.01,.005,.001):
        trial=choose(r,v,t+extra,distance,w)
        if trial is not None and len(trial)<=len(q)+1:
            q=trial
            break
    low,hi=[np.r_[0.,r[k].cumsum()] for k in ('lo','hi')]
    rad=np.zeros(len(v))
    for j in q:
        # Include the full first and last subspans crossing the occupied width.
        rad[(low[1:]>low[j]-w/2)&(low[:-1]<low[j]+w/2)]=t
    assert np.all((rad==0)|(v>rad)),r['key']
    info=dict(radial_mm=t,width_mm=w,indices=q,
        stations_mm=[r['c'][k,0].tolist() for k in q],
        along_mm=hi[q].tolist(),max_step_mm=float(max(np.diff(hi[[0,*q,-1]]))))
    return rad,info


def arrange(rows,graph,profiles,step=75.,priority=()):
    free,limits,neighbors=graph
    remaining=free.copy()
    def order(i):
        r=rows[i]
        a,b=limits[i:i+2]
        proportions=[]
        for d,w in profiles:
            mask=free[a:b]
            q,lo,hi=zones(r,mask,d,w)
            worst=max(np.diff(np.r_[0,hi[q],hi[-1]]))
            proportions.append(worst)
        return (r['key']not in priority,-min(proportions),-max(proportions),r['key'])
    result={}
    failed=[]
    radius=np.zeros_like(remaining)
    for i in sorted(range(144),key=order):
        r=rows[i]
        a,b=limits[i:i+2]
        for profile in profiles:
            rec=candidate(r,remaining[a:b],profile,step)
            if rec is not None:break
        if rec is None:
            failed.append(r['key'])
            continue
        rad,info=rec
        result[r['key']]=info
        radius[a:b]=rad
        u,v,gap=neighbors[i]
        np.minimum.at(remaining,v,gap-rad[u])
    assert np.all((radius==0)|(remaining>radius))
    return dict(routes=result,matched=len(result),missing=failed,step_mm=step,
            bands=sum(len(x['indices'])for x in result.values())),radius
