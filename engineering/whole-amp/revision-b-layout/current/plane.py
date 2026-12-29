"""Keep the full 0.075 mm ground planes. Solve LoopViz link equations in compact sparse storage."""
import gc
import json
from pathlib import Path
import sys
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import cg
import pyamg
from adapter import version,actual,finish,ROOT,E,sha,pcb,read,settings
from loopviz.solver.network import build_network,TerminalSpec
from foil import CONTROL,TILE
from dissipation import BARREL


def compact(g):
    # Release the covered grid and free-cell maps before building the symmetric solver.
    # Keep each horizontal edge's layer and midpoint on the half-mm heat grid.
    h=g.grid.h
    location=np.full(len(g.a),-1,dtype=np.int32)
    for idx,layer in enumerate(g.layers):
        for mask,dx,dy in [(layer.link_x,1,.5),(layer.link_y,.5,1)]:
            for j in range(0,len(mask),100):
                section=mask[j:j+100]
                y,x=np.where(section>=0)
                xx=((g.grid.x0+(x+dx)*h)/TILE).astype(np.int32)
                yy=((g.grid.y0+(j+y+dy)*h)/TILE).astype(np.int32)
                assert xx.max(initial=0)<1024 and yy.max(initial=0)<256
                location[section[y,x]]=xx+1024*yy+(idx<<18)
    g.layers.clear()
    assert (g.kind[location<0]==BARREL).all() and (g.kind[location>=0]!=BARREL).all()
    g.a=g.a.astype(np.int32)
    g.b=g.b.astype(np.int32)
    gc.collect()
    return location


def solve(g,a,b,current):
    # Symmetric Laplacian. Pin one node per floating component. Inject equal and opposite currents.
    size=g.n_nodes
    assert (np.isfinite(g.g)&(g.g>0)).all()
    left=sparse.csr_matrix((-g.g,(g.a,g.b)),shape=(size,size))
    m=left+left.T
    del left
    count,groups=sparse.csgraph.connected_components(m,directed=True,connection='weak')
    assert groups[a]==groups[b]
    anchors=np.full(count,size,dtype=np.int32)
    np.minimum.at(anchors,groups,np.arange(size,dtype=np.int32))
    anchors[groups[b]]=b
    del groups
    diag=np.bincount(g.a,g.g,minlength=size)+np.bincount(g.b,g.g,minlength=size)
    diag[anchors]+=1.e3
    m.setdiag(diag)
    m.sum_duplicates()
    m.sort_indices()
    del anchors,diag
    rhs=np.zeros(size)
    rhs[a]=current
    rhs[b]=-current
    print('plane.py compact',size,m.nnz,count,flush=True)
    np.random.seed(4217)
    ml=pyamg.ruge_stuben_solver(m,strength=('classical',{'theta':.2}),max_levels=19,max_coarse=128)
    logs=[]
    volts,status=cg(m,rhs,M=ml.aspreconditioner(),rtol=1.e-10,atol=1.e-15,maxiter=450,callback=lambda x:logs.append(None))
    res=float(np.max(abs(m@volts-rhs))/current)
    print('iterations',len(logs),'relative residual',res,flush=True)
    assert status==0 and res<1.e-6
    return volts,res


def trial(board,tag,h):
    first,end=CONTROL[tag]['GND']
    terms=[TerminalSpec(k,board.find_pads(*k.split('.'))) for k in (first,end)]
    amps=.01
    g=build_network(board,{'GND'},terms,settings(amps,h,15))
    print('plane.py',tag,h,g.n_nodes,len(g.a),g.warnings,flush=True)
    if h<.1:assert not g.warnings
    location=compact(g)
    a,b=g.terminals[first],g.terminals[end]
    v,res=solve(g,a,b,amps)
    resistance=float((v[a]-v[b])/amps)
    heat=g.g*(v[g.a]-v[g.b])**2
    assert abs(heat.sum()-resistance*amps**2)<1.e-6*heat.sum()
    bins=np.bincount(location+1,heat)
    total=float(heat.sum())
    # Drop less than one part in a billion of total power per tile. Retain the discarded bound.
    moment=bins[1:]
    active=np.flatnonzero(moment>total*1.e-9)
    fx=[[int(z>>18),int(z%1024),int(z//1024%256),float(moment[z])] for z in active]
    bx=[]
    for via in g.vias:
        levels={k:i for i,(_,k) in enumerate(via.layer_nodes)}
        for k in via.barrel_links:
            if heat[k]>0:
                bx.append([min(levels[g.a[k]],levels[g.b[k]]),via.x,via.y,float(heat[k])])
    assert abs(sum(row[-1] for row in bx)-bins[0])<1.e-12
    drop=1-float((moment[active].sum()+bins[0])/total)
    assert abs(drop)<.0005
    print(tag,h,resistance*1000,len(fx),drop,flush=True)
    return dict(net='GND',method='selected',source=first,sink=end,allocated=False,
        grid_mm=h,mohm=resistance*1000,watts=total,hole_W=float(bins[0]),residual=res,calculation_A=amps,
        tile_W=fx,hole_W_by_layer=bx,warnings=g.warnings,omitted_fraction=drop,full_plane=True)


def work(tag):
    ref=read(E/(tag+'-ground.json'))
    assert version()==ref['revision'] and sha(pcb(tag))==ref['pcb_hash']
    board=finish(actual(tag))
    coarse=trial(board,tag,.2)
    err=abs(coarse['mohm']/ref['cases'][0]['mohm']-1)
    assert err<1.e-6,err
    del coarse
    gc.collect()
    fine=trial(board,tag,.075)
    z=dict(revision=ref['revision'],pcb_hash=ref['pcb_hash'],tag=tag,group=fine,solver_hash=sha(Path(__file__)),
          solver_comparison_relative=err,earlier=ref['cases'],hardware_verified=False,release=False)
    assert sha(pcb(tag))==ref['pcb_hash']
    (E/(tag+'-plane.json')).write_text(json.dumps(z,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':work(sys.argv[1])
