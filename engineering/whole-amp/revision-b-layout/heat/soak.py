"""Estimate board warmup after a step in the settled heat sources. This is not an electrical startup."""
from pathlib import Path
import sys
import gc
import json
from dataclasses import asdict
import numpy as np
import pyamg
from scipy import sparse,linalg
from scipy.sparse.linalg import cg,LinearOperator
from runs import inputs,hashes,sources,Problem,TRIALS,E,sha_bytes
from mesh import dump

# Volumetric heat capacity in J/(mm^3 K). Deliberately exclude component and enclosure storage.
CU=8700.*385.*1.e-9
FR=1900.*1369.*1.e-9
TIMES=np.array([0.,1.,2.,5.,10.,20.,30.,60.,90.,120.,180.,240.,300.,450.,600.,900.,1200.,1800.,2700.,3600.])
WATCH=('R22','R21','C141','R142','R17','R514','R540','C29','C30','R801','R803','U4','U6','U630','U10','U11','U12')


def capacity(p,scale):
    m=p.m
    c=np.zeros(p.n)
    result={}
    for tag,b in m.net.boards.items():
        q=b.spec
        slab=q['fill']*b.h**2*q['d'][:,None,None]
        copper=q['layers']*q['foil'][:,None,None]
        # The hole was subtracted in the mask. Add its wall over the distance between foil centers.
        length=-np.diff(q['z'])
        barrel=q['walls']*length[:,None,None]
        x=CU*copper+FR*(slab-copper)
        x[:-1]+=CU*barrel/2
        x[1:]+=CU*barrel/2
        active=b.index>=0
        assert np.min(x[active])>0 and not x[~active].any()
        c[b.index[active]]=x[active]
        assert abs(slab.sum()-1.6*q['fill'].sum()*b.h**2)<1.e-6
        result[tag]=dict(laminate_mm3=float(slab.sum()-copper.sum()),foil_mm3=float(copper.sum()),
            hole_wall_mm3=float(barrel.sum()),J_K=float(x.sum()))
    for ref,grams in [('SK624',200.),('SK426',100.)]:
        c[m.sinks[ref]]=scale*grams*.9
        result[ref]=dict(assumed_g=scale*grams,J_K=scale*grams*.9)
    for ref,v in m.chips.items():
        c[v]=scale
        result[ref]=dict(J_K=scale)
    assert min(c)>0 and abs(c.sum()-sum(r['J_K'] for r in result.values()))<1.e-6
    return c,result


def shifted(m,q,c,s):
    a=LinearOperator(m.operator.shape,matvec=lambda v:m.operator@v+s*(c*v),dtype=float)
    if s<.012:pre=m.pre
    else:
        base=m.base+sparse.diags(s*c,format='csr')
        ml=pyamg.ruge_stuben_solver(base,strength=('classical',{'theta':.1}),max_levels=14,max_coarse=200)
        pre=ml.aspreconditioner(cycle='V')
    v,flag=cg(a,q,M=pre,atol=1.e-13,rtol=8.e-11,maxiter=360)
    residual=float(max(abs(a@v-q)))
    assert not flag and residual<1.e-8,(s,flag,residual)
    return v


def add(subspace,c,v):
    # Two passes of weighted modified Gram-Schmidt. Include the uniform state for energy balance.
    x=v.copy()
    initial=float(np.dot(c*x,x))**.5
    for step in range(2):
        for y in subspace:x-=y*np.dot(y,c*x)
    norm=float(np.dot(c*x,x))**.5
    if norm<initial*1.e-9:return
    subspace.append(x/norm)


def states(p,q,c,space,steady,verbose):
    m=p.m
    v=np.column_stack(space)
    k=np.empty((len(space),len(space)))
    for j,x in enumerate(space):k[:,j]=v.T@(m.operator@x)
    assert np.max(abs(k-k.T))<1.e-6
    lam,u=linalg.eigh(.5*(k+k.T))
    assert min(lam)>0
    power=u.T@(v.T@q)
    def projected(sec):
        z=np.exp(-lam*sec)
        return u@(-power*np.expm1(-lam*sec)/lam),u@(power*z)
    # Keep the times in seconds. Power is in W and the integral is in J.
    db=[]
    delta=[]
    top=low=0.
    state=0.
    steady_err=np.max(abs(v@(u@(power/lam))-steady))
    assert steady_err<.001,steady_err
    index=[p.ids.index(ref) for ref in WATCH]
    air=p.air
    for sec in TIMES:
        value,d=projected(sec)
        rise=v@value
        delta.append(rise.astype(np.float32))
        top=max(top,float(np.max(rise-steady)))
        low=min(low,float(rise.min()))
        speed=v@d
        watts_out=float(m.net.env@rise)
        accumulating=float(c@speed)
        diff=q.sum()-accumulating-watts_out
        state=max(state,float(abs(diff)))
        if not verbose:continue
        flow=m.operator@rise
        mismatch=np.linalg.norm(c*speed+flow-q)/np.linalg.norm(q)
        temp=p.p[index]@rise+air
        detail={r:float(rise[j]+air) for r,j in {**m.sinks,**m.chips}.items()}
        peaks={k:float(max(rise[b.index[b.index>=0]])+air) for k,b in m.net.boards.items()}
        db.append(dict(seconds=sec,pad_C=dict(zip(WATCH,temp.tolist(),strict=True)),solid_C=detail,peak_C=peaks,
                     stored_J=float(c@rise),absorbed_W=accumulating,out_W=watts_out,energy_error_W=diff,
                     relative_equation_error=float(mismatch)))
    return np.stack(delta),dict(order=len(space),state_diff_K=steady_err,negative_K=low,
                          above_final_K=top,max_energy_error_W=state,series=db)


def solve(p,s,scale):
    m=p.m
    q,budget,_,_,_=p.inputs(s)
    c,capacities=capacity(p,scale)
    steady,check=m.solve(q)
    space=[]
    for v in [np.ones(p.n),steady,q/c]:add(space,c,v)
    stages=[]
    previous=None
    for i,shifts in enumerate([[.001,.004,.016,.064,.256,1.,4.,16.,64.],
                  [.0005,.002,.008,.032,.128,.5,2.,8.,32.,128.]]):
        for shift in shifts:
            add(space,c,shifted(m,q,c,shift))
        delta,r=states(p,q,c,space,steady,i==1)
        stages.append({k:v for k,v in r.items() if k!='series'})
        print('soak.py',s.index,p.h,scale,'stage',i,stages[-1],flush=True)
        if previous is not None:
            change=[float(np.max(abs(a-b))) for a,b in zip(delta,previous,strict=True)]
            print('soak.py largest step difference',max(change),'K at',TIMES[np.argmax(change)],flush=True)
        previous=delta
    result=dict(grid_mm=p.h,condition=asdict(m.options),case=s.index,capacity=capacities,scale=scale,
             step_W=check['input_W'],bypass_W=budget['direct_to_air_W'],seconds=TIMES.tolist(),orders=stages,
             max_step_comparison_K=max(change),step_differences_K=change,series=r['series'],
             max_relative_error=max(t['relative_equation_error'] for t in r['series']))
    print('soak.py',result['max_relative_error'],result['series'][7]['pad_C']['R22'],flush=True)
    assert max(change)<.12 and r['max_energy_error_W']<1.e-5
    assert r['negative_K']>-.02 and r['above_final_K']<.02 and result['max_relative_error']<.03
    return result


def process(folder,h,arg,scales,dev):
    s,flag,src=inputs(folder,arg)
    assert flag is None
    script=sources()+src+[Path(__file__)]
    keys=hashes(script) if not dev else {}
    p=Problem(folder,h,TRIALS['target'],testing=dev)
    for scale in scales:
        r=solve(p,s,scale)
        if not dev:
            assert keys==hashes(script)
            r.update(hashes=keys,bridge_input=sha_bytes(s.bridge),hardware_verified=False,release=False)
            dump(E/f'soak-{arg}-{h:g}-{scale:g}.json',r)
        gc.collect()


if __name__=='__main__':
    for task in [k for k in sys.argv[2:] if not k.startswith('--')]:
        step,arg,scales=task.split(':')
        process(Path(sys.argv[1]),float(step),arg,map(float,scales.split(',')),'--dev' in sys.argv)
