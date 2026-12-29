"""Finite volumes at every foil depth. All interface conductances are in W/K."""
from dataclasses import dataclass
from functools import cached_property
from math import ceil
import numpy as np
import scipy.sparse as sparse
from scipy.ndimage import distance_transform_edt
from mesh import TAGS,load,read,E

CU=355.
FR=.25


@dataclass(frozen=True)
class Grid:
    tag:str
    spec:dict
    index:np.ndarray

    @classmethod
    def create(cls,tag,spec,start):
        active=spec['fill']>0
        k=np.full((len(spec['z']),*active.shape),-1,dtype=np.int32)
        k[:,active]=np.arange(start,start+len(k)*active.sum(),dtype=np.int32).reshape(len(k),-1)
        return cls(tag,spec,k)

    @cached_property
    def nearest(self):
        # A heat tile can land inside a drill. Transfer its energy to the nearest solid cell.
        return distance_transform_edt(self.index[0]<0,return_distances=False,return_indices=True)

    @property
    def h(self):return float(self.spec['h'])

    def index_at(self,layers,x,y):
        h=self.h
        i=(np.asarray(y)/h).astype(int)
        j=(np.asarray(x)/h).astype(int)
        assert i.min()>=0 and j.min()>=0 and i.max()<self.index.shape[1] and j.max()<self.index.shape[2]
        i,j=self.nearest[:,i,j]
        return self.index[layers,i,j]

    def contacts(self,part):
        # Spread the part loss over the numbered lands. Scale the weight by exposed area.
        ids=[]
        for num,_,x,y,w,h,r,dx,dy,*_ in part['pads']:
            if not num:continue
            n,m=[max(6,ceil(q/.10)) for q in (w,h)]
            xx,yy=np.meshgrid(((np.arange(n)+.5)/n-.5)*w,((np.arange(m)+.5)/m-.5)*h)
            good=(np.maximum(abs(xx)-w/2+r,0)**2+np.maximum(abs(yy)-h/2+r,0)**2<=r*r+1.e-9)
            if dx+dy>0:
                assert dx==dy
                good&=xx**2+yy**2>dx**2/4
            assert good.any()
            hit=self.index_at(0,x+xx[good],y+yy[good])
            ids.append((hit,w*h/(n*m)))
        assert ids,part
        k,num=np.unique(np.concatenate([a for a,b in ids]),return_inverse=True)
        p=np.bincount(num,weights=np.concatenate([np.full(len(a),b) for a,b in ids]))
        return k,p/p.sum()

    def cells(self,temperature,z):
        j=self.index[z]
        return np.where(j>=0,temperature[j],np.nan)


def contact(a,b,border):
    # Two half cells in series. Cap the connected area by the common metal width at the face.
    partial=2*a*b/np.maximum(a+b,1.e-30)
    return np.minimum(partial,border)


def conductance(q,foil_factor=1.,wall_factor=1.):
    """Return the x, y and z edge weights. No implicit convection in this function."""
    t=q['foil'][:,None,None]
    d=q['d'][:,None,None]
    f=q['fill']
    cu=q['layers']
    x=contact(f[:,:-1],f[:,1:],q['x'])
    y=contact(f[:-1,:],f[1:,:],q['y'])
    fx=contact(cu[:,:,:-1],cu[:,:,1:],q['fx'])
    fy=contact(cu[:,:-1,:],cu[:,1:,:],q['fy'])
    # Each horizontal edge represents a square. Convert sheet thickness from mm to m.
    gx=.001*(FR*x*d+(CU-FR)*fx*t*foil_factor)
    gy=.001*(FR*y*d+(CU-FR)*fy*t*foil_factor)
    area=f*q['h']**2
    # Treat the interfoil space as laminate. Do not add solder or component lead material.
    gz=.001*(FR*area+CU*wall_factor*q['walls'])/(-np.diff(q['z'])[:,None,None])
    return gx,gy,gz


class Network:
    def __init__(self,folder,h,nextra):
        self.boards={}
        self.size=0
        self.parts={}
        for name in TAGS:
            q=load(folder,name,h)
            b=self.boards[name]=Grid.create(name,q,self.size)
            self.size=int(b.index.max())+1
            self.parts[name]={ref:b.contacts(part) for ref,part in read(E/(name+'-geometry.json'))['parts'].items()
                              if any(v[0] for v in part['pads'])}
        self.solid_size=self.size
        self.size+=nextra
        self.env=np.zeros(self.size)
        self.side={}
        self.series=[]
        self.cross={}

    def flow(self,a,b,g,name=None):
        a,b,g=np.broadcast_arrays(a,b,g)
        take=(a>=0)&(b>=0)&(a!=b)&(g>0)
        row=(a[take].astype(np.int32),b[take].astype(np.int32),g[take].astype(float))
        if name:
            assert name not in self.cross
            self.cross[name]=row
        self.series.append(row)

    def sink(self,a,g,name):
        a,g=np.broadcast_arrays(a,g)
        x=(a>=0)&(g>0)
        self.side[name]=(a[x].copy(),g[x].copy())
        np.add.at(self.env,a[x],g[x])

    def wire(self,foil_factor=1.,wall_factor=1.):
        for tag,b in self.boards.items():
            gx,gy,gz=conductance(b.spec,foil_factor,wall_factor)
            k=b.index
            self.flow(k[:,:,:-1],k[:,:,1:],gx)
            self.flow(k[:,:-1,:],k[:,1:,:],gy)
            self.flow(k[:-1],k[1:],gz)

    def assemble(self):
        a,b,g=[np.concatenate(x) for x in zip(*self.series,strict=True)]
        self.series.clear()
        d=self.env+np.bincount(a,g,minlength=self.size)+np.bincount(b,g,minlength=self.size)
        assert min(d)>0
        left=sparse.csr_matrix((-g,(a,b)),shape=(self.size,self.size))
        mat=left+left.T+sparse.diags(d,format='csr')
        mat.sum_duplicates()
        mat.sort_indices()
        assert abs(mat@np.ones(self.size)-self.env).max()<2.e-12
        return mat

    def budget(self,rise):
        external={k:float(np.dot(g,rise[i])) for k,(i,g) in self.side.items()}
        crossing={k:dict(net_W=float(np.dot(g,rise[a]-rise[b])),
                         forward_W=float(np.sum(g*np.maximum(0,rise[a]-rise[b]))),
                         reverse_W=float(np.sum(g*np.maximum(0,rise[b]-rise[a]))))
                  for k,(a,b,g) in self.cross.items()}
        return external,crossing
