"""Compare coupled lead paths and local copper heating at the same fixed circuit currents."""
from dataclasses import asdict,replace
from pathlib import Path
import sys
import numpy as np
from scipy.sparse.linalg import LinearOperator,cg
from axial import Axial,Body
from evaluate import Problem,temperatures
import flow_vectors
from scenarios import full
from runs import TRIALS,inputs,sources,hashes,sha_bytes,store,E,read

ALPHA=.00393
REF_C=80.
SLOPE=ALPHA/(1+ALPHA*(REF_C-20))
DESIGNS={v.identifier:v for v in [
    Body(),Body('long',lift_mm=4.),Body('fast',lead_W_mK=200.),
    Body('slow',lead_W_mK=15.),Body('direct',air_fraction=1.)]}


def trace_power(p,detail,scale,foil):
    matrix=p.t
    at=matrix.matrix.T@scale
    sum_w=0.
    for o in matrix.groups:
        r=detail[o.tag][o.key]
        j=slice(o.start,o.end)
        raw=float(matrix.watt[j]@foil[j])
        now=float(at[j]@foil[j])
        assert abs(raw-(r['W'] or 0.))<1.e-10
        if r['W'] is not None:
            r['local_W']=now
            if raw>1.e-13:r['weighted_C']=REF_C+(now/raw-1)/SLOPE
            sum_w+=now
    return sum_w


def solve(p,s,d,extra=None):
    m=p.m
    item=Axial(p,d)
    net=m.net
    air=p.air
    q,budget,detail,ref,foil=p.inputs(s)
    watts=np.array([s.lands[k]['W'] for k in item.ref])
    assert np.isfinite(watts).all() and max(abs(ref[item.index]-m.options.to_board*watts))<1.e-9
    # Remove the original resistor estimate. Use actual electrical power for the new body node.
    without=q-p.deposit[item.index].T@ref[item.index]
    direct=budget['direct_to_air_W']-(1-m.options.to_board)*sum(watts)
    copper=p.t.matrix@foil
    r=without+item.source(watts)+copper*SLOPE*(air-REF_C)
    assert min(r)>-1.e-10 and min(copper)>-1.e-10
    if extra is not None:
        assert len(extra)==len(r)
        r+=extra
    def mul(t):
        return m.operator@t+item.coupling(t)-copper*(SLOPE*t)
    # Positive heat sink response limits the effect of the weak, positive copper feedback.
    steps=[]
    t,flag=cg(LinearOperator(m.operator.shape,matvec=mul,dtype=float),r,M=m.pre,
              atol=1.e-13,rtol=2.e-10,maxiter=750,callback=lambda x:steps.append(1))
    err=float(max(abs(mul(t)-r)))
    assert flag==0 and err<1.e-8 and min(t)>-1.e-5,(flag,err,min(t))
    bodies,deposits,gas=item.report(t,watts,air)
    local=1+SLOPE*(air+t-REF_C)
    fixed=without+deposits+copper*(local-1)
    if extra is not None:fixed+=extra
    assert max(abs(m.operator@t-fixed))<1.e-8
    total=trace_power(p,detail,local,foil)
    assert abs(sum(copper*local)-total)<1.e-9
    new=budget['part_W']+total
    env,cross=net.budget(t)
    outside=gas+direct+sum(env.values())-(extra.sum() if extra is not None else 0.)
    assert abs(new-outside)<1.e-6,(new,outside)
    lands=p.p@t+air
    byref={}
    for j,(tag,k) in enumerate(p.names):
        ix=p.p.indices[p.p.indptr[j]:p.p.indptr[j+1]]
        byref[k]=dict(mean_C=float(lands[j]),peak_C=float(max(t[ix])+air))
    result=dict(iterations=len(steps),max_residual_W=err,nodes=p.n,case=s.index,
        condition=asdict(m.options),lead_case=asdict(d),mm=p.h,devices=bodies,parts=s.lands,paths=detail,
        board=temperatures(m,t,air),land_C=byref,return_step_mm=p.t.plan,
        watts=dict(device=budget['part_W'],copper_80=budget['copper_W'],copper_local=total,direct_air_other=direct,
           axial_air=gas,external=env,other_input=0. if extra is None else float(extra.sum()),net_out=outside,net_in=new),
        conservation_error_W=outside-new,
        balance=dict(solid=cross,radiant=m.rad.budget(t),
           sinks_C={k:float(t[i]+air) for k,i in m.sinks.items()},
           junction_C={k:float(t[i]+air) for k,i in m.chips.items()}))
    return result,t


def process(folder,pitch,which,args,designs,dev=False):
    files=sources()+[Path(__file__),Path(__file__).with_name('axial.py')]
    sol=Problem(folder,pitch,TRIALS[which],testing=dev)
    for arg in args:
        s,flag,src=inputs(folder,arg)
        assert flag is None
        saved=hashes(files+src) if not dev else {}
        for label in designs:
            v,t=solve(sol,s,DESIGNS[label])
            r=v['devices']['R22']
            print('coupled.py',label,arg,pitch,'R22',
                  [round(a,3) for a in [r['body_C'],*r['pad_C'],*r['to_pad_W']]],
                  'peak',[round(q['peak_C'],3) for q in v['board'].values()],
                  'W',v['watts']['copper_local'],v['conservation_error_W'],flush=True)
            if not dev:
                assert saved==hashes(files+src)
                v['heat_flow']=flow_vectors.result(sol,t)
                v.update(hashes=saved,bridge_input=sha_bytes(s.bridge),hardware_verified=False,release=False,
                         input=full(s),external=s.off)
                store(f'{which}_{label}-{pitch:g}-{arg}',v,sol.contours(t))


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for job in [s for s in sys.argv[2:] if not s.startswith('--')]:
        key,h,cases,kinds=job.split(':')
        process(folder,float(h),key,cases.split(','),kinds.split(','),'--dev' in sys.argv)
