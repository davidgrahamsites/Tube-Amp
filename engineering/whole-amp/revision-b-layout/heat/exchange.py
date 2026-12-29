"""Linear heat exchange between plates. Use patch areas and projected angles. No fluid solver."""
from itertools import combinations
import numpy as np
from scipy import sparse
from mesh import E,read


def divide(xyz,areas,index,direction,name,h):
    # Group volumes by 3-D position. Keep the exact active area of each group.
    xyz=xyz.reshape(-1,3)
    index=index.ravel()
    areas=areas.ravel()
    ok=(index>=0)&(areas>0)
    index,areas,xyz=index[ok],areas[ok],xyz[ok]
    labels,ids=np.unique((xyz/h).astype(np.int32),axis=0,return_inverse=True)
    ids=ids.ravel()
    total=np.bincount(ids,areas)
    centers=np.stack([np.bincount(ids,areas*q)/total for q in xyz.T],axis=1)
    assert abs(np.sum(total)-np.sum(areas))<1.e-7
    return dict(name=name,normal=direction,xyz=centers,area=total,cell=index,
        patch=ids,weight=areas/total[ids],area_cell=areas)


def arrangement(net,sinks,step):
    fit=read(E/'fit.json')
    trial=fit['settings']
    assert trial['main'][:2]==trial['power'][:2]
    groups=[]
    for tag,b in net.boards.items():
        u,v,w=trial[tag]
        d=trial['thickness']
        y,x=(np.indices(b.index[0].shape)+.5)*b.h
        area=b.spec['fill']*b.h**2
        for k,label,sign in [(0,'front',1),(-1,'rear',-1)]:
            off=0 if sign>0 else -d
            normal=(0,0,sign)
            if tag=='reverb':
                # F.Cu faces toward positive tray X. The top board edge is 72 mm above the datum.
                normal=(sign,0,0)
                xyz=np.stack([np.full_like(x,u+off),v+x,w+72-y],-1)
            else:
                xyz=np.stack([u+x,v+y,np.full_like(y,w+off)],-1)
            groups.append(divide(xyz,area,b.index[k],normal,tag+'.'+label,step))
    for name,k in sinks.items():
        x0,y0,x1,_=fit['sink_boxes'][name]
        # Model the flat face only. Center the trial 75 mm extrusion in the 85 mm tray.
        ny,nx=int(np.ceil(75/step)),int(np.ceil((x1-x0)/step))
        j,i=np.indices((ny,nx))+.5
        xyz=np.stack([x0+(x1-x0)*i/nx,np.full_like(i,y0),5+75*j/ny],-1)
        area=np.full_like(j,(x1-x0)*75/(nx*ny))
        face=divide(xyz,area,np.full(j.shape,k),[0,-1,0],name,.5*step)
        assert len(face['area'])==nx*ny
        face['dims']=((x1-x0)/nx,75/ny)
        groups.append(face)
    return groups


def sink_factor(a,b):
    # Integrate over the sink rectangle. A point approximation fails in the small rear gap.
    x,y,z=[c[:,None] for c in a['xyz'].T]
    u,v,w=[c[None,:] for c in b['xyz'].T]
    dw,dh=b['dims']
    gap=v-y
    sign=a['normal'][2]
    near=np.maximum(0,sign*(w-z)-dh/2)
    far=np.maximum(0,sign*(w-z)+dh/2)
    if a['name'] in ('main.rear','power.front'):
        far=np.minimum(far,50.2)
    def primitive(r):
        d=np.sqrt(gap**2+r**2+1.e-24)
        return gap/(2*np.pi*d)*(np.arctan((u+dw/2-x)/d)-np.arctan((u-dw/2-x)/d))
    return a['area'][:,None]*np.where((gap>0)&(far>near),primitive(near)-primitive(far),0.)


def kernel(a,b):
    if 'dims' in b and a['normal'][2]!=0:return sink_factor(a,b)
    d=b['xyz'][None,:,:]-a['xyz'][:,None,:]
    ra=np.einsum('ijk,k->ij',d,a['normal'])
    rb=-np.einsum('ijk,k->ij',d,b['normal'])
    front=(ra>0)&(rb>0)
    # Only the space between decks sees the opposite plate. Ignore openings and fringe paths
    # behind a deck when modeling a tall object such as a sink or the vertical reverb board.
    for group,other,transpose in [(a,b,False),(b,a,True)]:
        name=group['name']
        deck=other['xyz'][:,2]
        if name in ('main.rear','power.front'):
            z=(deck>=12.6)&(deck<=62.8)
            z|=np.isclose(deck,12.6)|np.isclose(deck,62.8)
            front&=z[:,None] if transpose else z[None,:]
    r2=np.sum(d*d,axis=-1)
    areas=a['area'][:,None]*b['area'][None,:]
    return np.where(front,areas*ra*rb/(np.pi*np.maximum(r2**2,1.e-16)),0.)


class Exchange:
    def __init__(self,net,sinks,conv,rad,step):
        regions=arrangement(net,sinks,step)
        edge=0
        ids=[]
        col=[]
        v=[]
        spans={}
        for q in regions:
            ids.append(q['patch']+edge)
            col.append(q['cell'])
            v.append(q['weight'])
            q['span']=spans[q['name']]=slice(edge,edge+len(q['area']))
            edge+=len(q['area'])
        self.average=sparse.csr_matrix((np.concatenate(v),(np.concatenate(ids),np.concatenate(col))),
                                      shape=(edge,net.size))
        assert abs(self.average@np.ones(net.size)-1).max()<1.e-9
        view=np.zeros((edge,edge))
        for a,b in combinations(regions,2):
            inter=kernel(a,b)
            view[a['span'],b['span']]=inter
            view[b['span'],a['span']]=inter.T
        area=np.concatenate([q['area'] for q in regions])
        self.raw_max=float((view.sum(1)/area).max())
        # Preserve reciprocity if a finite patch overfills its hemisphere.
        limit=np.maximum(view.sum(1)/area,1.)
        view/=np.maximum(limit[:,None],limit[None,:])
        assert (view.sum(1)<=area+1.e-7).all() and np.max(abs(view.T-view))<1.e-9
        self.spans=spans
        self.conductance=view*rad*1.e-6
        self.diag=self.average.T@self.conductance.sum(1)
        self.pairs={}
        self.matrix=sparse.csr_matrix(self.conductance)
        for a in regions:
            name=a['name']
            take=a['span']
            self.pairs[name]={k:float(view[take,t].sum()/area[take].sum()) for k,t in spans.items()
                              if view[take,t].sum()>0}
            if name in sinks:continue
            heated=area[take]-view[take].sum(1)
            assert min(heated)>-1.e-7
            wall=np.maximum(0,heated[a['patch']])*a['weight']
            net.sink(a['cell'],1.e-6*(conv*a['area_cell']+rad*wall),name)

    def incoming(self,rise):
        return self.average.T@(self.matrix@(self.average@rise))

    def budget(self,rise):
        t=self.average@rise
        out={}
        for (a,i),(b,j) in combinations(self.spans.items(),2):
            g=self.conductance[i,j]
            if np.max(g)==0:continue
            values=g*(t[i,None]-t[None,j])
            out[a+' to '+b]=dict(net_W=float(values.sum()),forward_W=float(np.maximum(0,values).sum()),
                                  reverse_W=float(np.maximum(0,-values).sum()))
        return out
