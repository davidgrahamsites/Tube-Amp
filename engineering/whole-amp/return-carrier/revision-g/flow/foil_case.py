"""Solve one signed terminal load on real LoopViz copper. Preserve cross terms in the current moments."""
from sources import G,D,L,W,PCB,HERE,E,read,sha,write,OFF
from terminals import groups
from pathlib import Path
import gc,json,sys
import numpy as np
from scipy.sparse.linalg import cg
import pyamg
sys.path.insert(0,str(D/'current'))
import rail_grid
from cables import ports,settings,dissipation,load_board,version
H=.065
TILE=.5
NX,NY=216,128
N=NX*NY
LAYERS=['F.Cu']+['In%d.Cu'%i for i in range(1,7)]+['B.Cu']
OUT=E/'current.json'


def address(g):
    """Place every conductive edge on the heat grid. Keep barrel segments on both end layers."""
    loc=np.full(len(g.a),-1,np.int32)
    for layer in g.layers:
        z=LAYERS.index(layer.name)
        for links,ox,oy in ((layer.link_x,1,.5),(layer.link_y,.5,1.)):
            for j in range(0,len(links),48):
                region=links[j:j+48]
                y,x=np.where(region>=0)
                u=np.floor((g.grid.x0+(x+ox)*g.grid.h-90)/TILE).astype(np.int32)
                v=np.floor((g.grid.y0+(y+j+oy)*g.grid.h-65)/TILE).astype(np.int32)
                assert np.all((u>=0)&(u<NX)&(v>=0)&(v<NY))
                loc[region[y,x]]=u+NX*v+z*N
    assert np.array_equal(loc<0,g.kind==dissipation.BARREL)
    barrel=np.nonzero(loc<0)[0]
    for via in g.vias:
        layers={i:LAYERS.index(k) for k,i in via.layer_nodes}
        for k in via.barrel_links:
            a,b=sorted((layers[g.a[k]],layers[g.b[k]]))
            assert b==a+1
            loc[k]=int((via.x-90)/TILE)+NX*int((via.y-65)/TILE)+a*N
    assert loc.min()>=0
    g.layers.clear()
    g.a=g.a.astype(np.int32)
    g.b=g.b.astype(np.int32)
    gc.collect()
    return loc,barrel


def modes(m,coeff):
    # Factor the signed moment matrix first. Per-net SVD removes only numerical null modes.
    vals,x=np.linalg.eigh(m)
    assert np.min(vals)>-1.e-12
    use=vals>1.e-13
    v=(coeff@x[:,use])*np.sqrt(vals[use])[None,:]
    u,d,_=np.linalg.svd(v,full_matrices=False)
    take=d>max(d)*1.e-10
    rhs=u[:,take]*d[take]
    assert np.max(np.abs(rhs.sum(axis=0)))<1.e-8
    rhs[0]=-rhs[1:].sum(axis=0)
    expected=coeff@m@coeff.T
    assert np.max(np.abs(rhs@rhs.T-expected))<max(1.e-18,1.e-8*np.max(np.abs(expected)))
    return rhs


def network(board,net,labels):
    terms=[]
    native_names=set()
    for name in labels:
        pad=[]
        for pin in name.split('+'):
            items=board.find_pads(*pin.split('.'))
            assert items and all(q.net.split('/')[-1]==net for q in items),(net,pin)
            pad.extend(items)
        native_names.update(p.net for p in pad)
        terms.append(ports.TerminalSpec(name,pad))
    assert len(native_names)==1
    g=ports.build_network(board,native_names,terms,settings(1.,H,15))
    assert not g.warnings,(net,g.warnings)
    keys=[g.terminals[n]for n in labels]
    assert len(set(keys))==len(keys),(net,keys)
    return g,keys


def response(b,net,assign,m):
    labels=list(assign)
    coeff=np.asarray(list(assign.values()))
    currents=modes(m,coeff)
    g,keys=network(b,net,labels)
    loc,barrel=address(g)
    a,count=rail_grid.laplace(g,keys)
    np.random.seed(7281)
    ml=pyamg.ruge_stuben_solver(a,strength=('classical',{'theta':.2}),max_levels=19,max_coarse=96)
    pre=ml.aspreconditioner()
    print('foil_case.py',net,len(keys),g.n_nodes,'nodes',currents.shape[1],'independent loads',flush=True)
    watts=np.zeros(len(g.a))
    err=work=0.
    vrms2=np.zeros(len(keys))
    for column in currents.T:
        rhs=np.zeros(g.n_nodes)
        rhs[keys]=column
        potential,status=cg(a,rhs,M=pre,rtol=2.e-10,atol=1.e-16,maxiter=460)
        residual=float(np.max(np.abs(a@potential-rhs)))
        assert status==0 and residual<1.e-8,(status,residual)
        err=max(err,residual)
        voltage=potential[keys]-potential[keys[0]]
        vrms2+=voltage*voltage
        work+=float(column@voltage)
        for j in range(0,len(watts),240000):
            s=slice(j,j+240000)
            watts[s]+=(potential[g.a[s]]-potential[g.b[s]])**2*g.g[s]
    del a,ml,pre
    assert abs(watts.sum()-work)<max(1.e-13,work*1.e-6),(net,work,watts.sum())
    assert np.min(watts)>=0 and work>0
    amps=np.sqrt(np.maximum(0,np.diag(coeff@m@coeff.T)))
    body=float(watts[barrel].sum())
    watts[barrel]*=.5
    tiles=np.bincount(loc,weights=watts,minlength=8*N)
    tiles+=np.bincount(loc[barrel]+N,weights=watts[barrel],minlength=8*N)
    assert abs(tiles.sum()-work)<max(1.e-13,work*1.e-6)
    tiles=tiles.reshape(8,NY,NX)
    info=dict(node_count=g.n_nodes,components=int(count),modes=currents.shape[1],
        worst_KCL_A=err,terminal_W=work,sheet_and_barrel_W=float(tiles.sum()),barrel_W=body,
        layers_W=tiles.sum(axis=(1,2)).tolist(),reference=labels[0],rms_A=dict(zip(labels,amps.tolist())),
        relative_rms_V=dict(zip(labels,np.sqrt(vrms2).tolist())),coeff=dict(zip(labels,coeff.tolist())),
        warnings=list(g.warnings))
    return tiles,info


def evidence():
    return {str(p.relative_to(W)):sha(p)for p in [PCB,HERE/'terminals.py',Path(__file__),
        E/'sources.json',Path(rail_grid.__file__),Path(ports.__file__),L/'current/adapter.py']}


def solve(work,check):
    b=load_board(PCB)
    assert b.copper_layers==LAYERS and not b.warnings and not b.stackup.defaults_used
    assert len(list(b.pads()))==815 and len(b.vias)==500 and len(b.tracks)==1857
    data=read(E/'sources.json')
    signals=groups(data)
    assert len(signals)==31
    m=np.asarray(data['moments'])
    active=read(G/'evidence/identity.json')['components']
    actual={n for v in active.values()for n in v['pins'].values()if n}
    assert len(actual)==177 and not set(signals)-actual
    folder=work/'carrier-g'
    folder.mkdir(exist_ok=True)
    version_id=version()
    memo=evidence()
    digest=json.dumps([memo,version_id],sort_keys=True)
    totals=np.zeros((8,NY,NX))
    detail={}
    for k,v in sorted(signals.items(),key=lambda kv:(kv[0]in ('VA','VP','GND','V3'),kv[0]=='GND',kv[0])):
        target=folder/(k+'.npz')
        restore=False
        if target.exists():
            with np.load(target,allow_pickle=False)as z:
                if str(z['stamp'])==digest:
                    tiles=z['cells']
                    info=json.loads(str(z['data']))
                    restore=True
        if not restore:
            assert not check,('missing cache',k)
            tiles,info=response(b,k,v,m)
            tmp=target.with_suffix('.part.npz')
            np.savez_compressed(tmp,stamp=digest,cells=tiles,data=json.dumps(info,allow_nan=False))
            tmp.replace(target)
            gc.collect()
        assert tiles.shape==totals.shape and np.min(tiles)>=0
        assert abs(tiles.sum()-info['terminal_W'])<max(1.e-13,info['terminal_W']*1.e-6)
        assert info['worst_KCL_A']<1.e-8 and not info['warnings']
        assert info['coeff']=={n:q.tolist()for n,q in v.items()}
        detail[k]=dict(info,cache_sha256=sha(target))
        totals+=tiles
        if not check:print('foil_case.py complete',len(detail),k,round(info['terminal_W']*1.e3,7),'mW',flush=True)
    assert evidence()==memo
    out=dict(sources=memo,layout=sha(PCB),loopviz=version_id,pitch_mm=H,thermal_tile_mm=TILE,
        temperature_C=80.,wall_um=15,net_count=len(detail),signals=detail,missing=sorted(actual-set(signals)),
        heat_W=float(totals.sum()),plated_W=sum(v['barrel_W']for v in detail.values()),
        layers_W=totals.sum(axis=(1,2)).tolist(),**OFF)
    write(OUT,out,check)
    print('foil_case.py',len(detail),'nets',out['heat_W'],'W',out['plated_W'],'W barrel')
    return totals


if __name__=='__main__':
    assert __debug__
    solve(Path(sys.argv[1]),'--check'in sys.argv)
