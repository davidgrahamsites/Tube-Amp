"""Couple the two heat sinks to the stacked boards. Solve rises over a controlled uniform air temperature."""
from dataclasses import dataclass,asdict
import sys
from pathlib import Path
import numpy as np
import pyamg
from scipy import sparse
from scipy.sparse.linalg import LinearOperator,cg
from solid import Network
from exchange import Exchange
from mesh import E,read,dump

SINK=['SK624','SK426']
TABS=['U4','U5','U6','U7']


@dataclass(frozen=True)
class Conditions:
    identifier:str='target'
    air:float=70.
    convection:float=4.
    exchange:float=5.
    coefficients:tuple=(1.,2.,.5)
    contact:float=0.
    to_board:float=.6
    lead:float=60.
    foil:float=1.
    wall:float=1.
    patch:float=12.


def resistance(data):
    a,b,m=data.coefficients
    assert min(a,b)>m>=0
    return np.array([[a,m],[m,b]])


def connect(model,opt):
    src=read(E/'regulator-heat.json')
    assignment=read(E/'fit.json')['settings']['sink_assignment']
    assert assignment=={'SK624':['U4'],'SK426':['U5','U6','U7']}
    mt=model.net
    s=list(model.sinks.values())
    # Inverting the specified two-port thermal resistance gives air and mutual conductance.
    y=np.linalg.inv(resistance(opt))
    mt.flow(s[0],s[1],-y[0,1],'SK624 to SK426')
    for i,key in enumerate(SINK):
        # Allocate some of the sink transfer to facing boards. Hold the self coefficient at fixed air.
        g=y[i].sum()-model.rad.diag[s[i]]
        assert g>0
        mt.sink(s[i],g,key)
        for ref in assignment[key]:
            r=src['junction_to_case_K_W'][ref]+src['contact_K_W'][ref]+opt.contact
            node=model.chips[ref]
            mt.flow(node,s[i],1/r,ref+' to '+key)
            if opt.lead>0:
                lands,share=mt.parts['power'][ref]
                mt.flow(node,lands,share/opt.lead,ref+' to lands')


class Model:
    def __init__(self,folder,h,opt):
        np.random.seed(781)
        self.options=opt
        net=self.net=Network(folder,h,len(SINK)+len(TABS))
        self.sinks={k:net.solid_size+i for i,k in enumerate(SINK)}
        self.chips={k:net.solid_size+len(SINK)+i for i,k in enumerate(TABS)}
        net.wire(opt.foil,opt.wall)
        self.rad=Exchange(net,self.sinks,opt.convection,opt.exchange,opt.patch)
        connect(self,opt)
        a=net.assemble()+sparse.diags(self.rad.diag,format='csr')
        self.base=a
        self.operator=LinearOperator(a.shape,matvec=lambda x:a@x-self.rad.incoming(x),dtype=np.float64)
        assert np.max(abs(self.operator@np.ones(net.size)-net.env))<1.e-10
        print('assembly.py',h,opt.identifier,net.size,a.nnz,self.rad.raw_max,flush=True)
        self.ml=pyamg.ruge_stuben_solver(a,strength=('classical',{'theta':.1}),max_levels=18,max_coarse=260)
        self.pre=self.ml.aspreconditioner(cycle='V')

    def solve(self,p,guess=None):
        iterations=[]
        def count(x):iterations.append(None)
        t,flag=cg(self.operator,p,x0=guess,M=self.pre,atol=1.e-13,rtol=2.e-10,maxiter=600,callback=count)
        residual=self.operator@t-p
        assert not flag and np.max(abs(residual))<1.e-8,(flag,max(abs(residual)))
        if np.min(p)>=0:assert min(t)>-1.e-5
        outside,cross=self.net.budget(t)
        rad=self.rad.budget(t)
        err=sum(outside.values())-sum(p)
        assert abs(err)<max(2.e-8,1.e-8*sum(abs(p))),err
        q=dict(iterations=len(iterations),max_residual_W=float(max(abs(residual))),
               input_W=float(p.sum()),out_W=sum(outside.values()),error_W=float(err),
               boundaries_W=outside,solid=cross,radiant=rad,
               sinks_C={k:self.options.air+float(t[i]) for k,i in self.sinks.items()},
               junction_C={k:self.options.air+float(t[i]) for k,i in self.chips.items()})
        return t,q


def check(folder):
    opt=Conditions('no_coupling',exchange=0.,lead=0.)
    ref=read(E/'regulator-heat.json')['cases']['earlier_wiring']['results']['target']['peak']
    m=Model(folder,2.,opt)
    v=np.zeros(m.net.size)
    for k,i in m.chips.items():v[i]=ref['power_W'][k]
    t,totals=m.solve(v)
    err=max(abs(totals['junction_C'][k]-ref['junction_C'][k]) for k in TABS)
    assert err<1.e-6 and max(abs(t[:m.net.solid_size]))<1.e-5,err
    del m
    m=Model(folder,2.,Conditions())
    air=m.net.env*10
    t,uniform=m.solve(air)
    spread=float(np.max(abs(t-10)))
    assert spread<1.e-4,spread
    v[m.chips['U4']]=0.
    i,w=m.net.parts['power']['R801']
    v[i]+=1.*w
    t,first=m.solve(v)
    other=np.zeros_like(v)
    j,w=m.net.parts['main']['R4']
    other[j]+=w
    s,second=m.solve(other)
    reciprocal=float(abs(s@v-t@other))
    assert reciprocal<1.e-7
    one,z=m.solve(v+other)
    linear=float(max(abs(one-s-t)))
    assert linear<1.e-5
    print('independent sinks K',err,'uniform K',spread,'reciprocal',reciprocal,'superposition K',linear,flush=True)
    print('heat exchange',m.rad.pairs,flush=True)
    dump(E/'thermal-check.json',dict(independent_sink_error_K=err,uniform_error_K=spread,
         reciprocal_error_WK=reciprocal,superposition_error_K=linear,case=asdict(m.options),
         uniform=uniform,test=z,view=m.rad.pairs,max_raw_view=m.rad.raw_max,hardware_verified=False,release=False))


if __name__=='__main__':check(Path(sys.argv[1]))
