"""Use one compact conductance matrix per filled net. Reuse its preconditioner for every pad."""
from itertools import combinations_with_replacement as pairs
import gc
import numpy as np
import pyamg
from scipy import sparse
from scipy.sparse.linalg import cg
from cables import ports,settings,dissipation

# U2 pin groups are explicitly tied at the package in this current sharing trial.
PINS={'GND':'U2.22+U2.25+U2.28+U2.33 C17.2 C18.2 J2.2 C20.2 C21.2 U1.4',
      'BENCH_15V':'U2.18+U2.19 J2.1 C20.1 C21.1 U1.8 U2.17 U2.31+U2.32'}
NX,NY=216,128
N=NX*NY


def compact(g):
    # Return absolute sheet tile positions and absolute via locations in mm.
    h=g.grid.h
    loc=np.full(len(g.a),-1,np.int32)
    for i,r in enumerate(g.layers):
        for links,dx,dy in ((r.link_x,1,.5),(r.link_y,.5,1)):
            for j in range(0,len(links),64):
                region=links[j:j+64]
                y,x=np.where(region>=0)
                u=np.floor(2*(g.grid.x0+(x+dx)*h)-180).astype(np.int32)
                v=np.floor(2*(g.grid.y0+(j+y+dy)*h)-130).astype(np.int32)
                assert np.all((u>=0)&(u<NX)&(v>=0)&(v<NY))
                loc[region[y,x]]=u+NX*v+N*i
    assert np.array_equal(loc<0,g.kind==dissipation.BARREL)
    g.layers.clear()
    g.a=g.a.astype(np.int32)
    g.b=g.b.astype(np.int32)
    holes=[]
    for via in g.vias:
        layers={k:i for i,(_,k)in enumerate(via.layer_nodes)}
        for k in via.barrel_links:
            a,b=sorted((layers[g.a[k]],layers[g.b[k]]))
            assert b==a+1 and len(layers)==4
            loc[k]=4*N+len(holes)
            holes.append([1,a,via.x,via.y])
    assert loc.min()>=0
    sheet=np.flatnonzero(np.bincount(loc,minlength=4*N)[:4*N])
    data=np.column_stack((sheet*0,sheet//N,180+sheet%NX,130+sheet%N//NX))
    table=np.vstack((data,holes))
    idx=np.full(4*N+len(holes),-1,np.int32)
    idx[sheet]=np.arange(len(sheet))
    idx[4*N:]=len(sheet)+np.arange(len(holes))
    loc=idx[loc]
    assert loc.min()==0 and loc.max()==len(table)-1
    gc.collect()
    return loc,table


def laplace(g,keys):
    n=g.n_nodes
    off=sparse.csr_matrix((-g.g,(g.a,g.b)),shape=(n,n))
    a=off+off.T
    del off
    count,labels=sparse.csgraph.connected_components(a,directed=True,connection='weak')
    assert len(set(labels[keys]))==1
    anchors=np.full(count,n,dtype=np.int32)
    np.minimum.at(anchors,labels,np.arange(n,dtype=np.int32))
    anchors[labels[keys[0]]]=keys[0]
    del labels
    d=np.bincount(g.a,g.g,minlength=n)+np.bincount(g.b,g.g,minlength=n)
    d[anchors]+=1.e3
    a.setdiag(d)
    a.sum_duplicates()
    a.sort_indices()
    return a,count


def response(board,name,h):
    labels=PINS[name].split()
    terms=[]
    for label in labels:
        pads=[p for term in label.split('+') for p in board.find_pads(*term.split('.'))]
        assert len(pads)==len(label.split('+')) and {p.net for p in pads}=={name}
        terms.append(ports.TerminalSpec(label,pads))
    g=ports.build_network(board,{name},terms,settings(1.,h,15))
    print('rail_grid.py',name,h,g.n_nodes,len(g.a),g.warnings,flush=True)
    assert all(x.startswith('narrowest loop track') and h>.08 for x in g.warnings),g.warnings
    keys=[g.terminals[x] for x in labels]
    assert len(keys)==len(set(keys))==7
    loc,xyz=compact(g)
    a,count=laplace(g,keys)
    np.random.seed(11408)
    ml=pyamg.ruge_stuben_solver(a,strength=('classical',{'theta':.2}),max_levels=19,max_coarse=96)
    pre=ml.aspreconditioner()
    use=np.zeros((len(keys)-1,g.n_nodes))
    errors=[]
    for i,k in enumerate(keys[1:]):
        rhs=np.zeros(g.n_nodes)
        rhs[keys[0]]=1.
        rhs[k]=-1.
        v,status=cg(a,rhs,M=pre,rtol=1.e-10,atol=1.e-15,maxiter=450)
        err=float(np.max(np.abs(a@v-rhs)))
        assert status==0 and err<1.e-6,(labels[i+1],status,err)
        errors.append(err)
        use[i]=v
    del pre,ml,a
    gc.collect()
    r=use[:,keys[0],None]-use[:,keys[1:]]
    sym=float(np.max(abs(r-r.T)))
    assert sym<1.e-7 and np.linalg.eigvalsh(r).min()>0
    basis=list(pairs(range(len(r)),2))
    bins=np.zeros((len(xyz),len(basis)))
    # The signed cross term includes both orders. The input is E[I_i I_j].
    for j in range(0,len(g.a),160000):
        take=slice(j,j+160000)
        dv=use[:,g.a[take]]-use[:,g.b[take]]
        z=loc[take]
        for col,(l,k) in enumerate(basis):
            w=dv[l]*dv[k]*g.g[take]*(1. if l==k else 2.)
            bins[:,col]+=np.bincount(z,weights=w,minlength=len(bins))
    reference=np.array([r[i,k] if k==i else r[i,k]+r[k,i] for i,k in basis])
    loss=float(max(abs(bins.sum(axis=0)-reference)))
    assert loss<max(1.e-10,.00001*np.max(r))
    print('rail_grid.py total',name,h,np.round(np.diag(r)*1000,4).tolist(),loss,flush=True)
    return dict(net=name,anchor=labels[0],sinks=labels[1:],grid_mm=h,residual=max(errors),nodes=g.n_nodes,
        warnings=g.warnings,components=count,reciprocity_ohm=sym,conservation_ohm=loss,rows=len(bins),
        terminal_ohm=r.tolist(),elements=basis),np.column_stack((xyz,bins))
