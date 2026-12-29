"""Separate the C30 hot pad's own heating, other parts and copper response by reciprocity."""
from pathlib import Path
from unittest.mock import patch
import json,sys,gc
import numpy as np
import plug_cases as plan
from plug_cases import ref,use,read,sha,HOLD
from assembly_cases import bank,heat,E
from review_can_ports import Response,CONTROL,CANS
cp=heat.coupled
PULSE=.25


def contributions(p,item,s,obs,seed):
    q,_,_,ref,foil=p.inputs(s)
    copper=p.t.matrix@foil
    initial=copper*(1+cp.SLOPE*(p.air-cp.REF_C))
    observed=obs['land_C']
    def apply(x):return p.m.operator@x+item.coupling(x)-copper*(cp.SLOPE*x)
    add=np.zeros(p.n)
    add[seed]=PULSE
    mat=cp.LinearOperator((p.n,p.n),matvec=apply,dtype=float)
    results,flag=cp.cg(mat,add,M=p.m.pre,rtol=2.e-10,atol=1.e-13,maxiter=750)
    err=float(max(abs(apply(results)-add)))
    assert flag==0 and err<1.e-8 and min(results)>-1.e-6
    signal=results/PULSE
    def report(x):return float(x@signal)
    heat=ref*(p.deposit@signal)
    watts=np.array([s.lands[k]['W']for k in item.ref])
    heat[item.index]=0.
    amounts={k:float(d)for k,d in zip(p.ids,heat,strict=True)if d>0}
    for i,(name,w)in enumerate(zip(item.ref,watts,strict=True)):
        if w>0:
            unit=np.zeros_like(watts)
            unit[i]=w
            amounts[name]=report(item.source(unit))
    delta=report(initial)
    total=sum(amounts.values())+delta
    peak=observed['C30']['peak_C']
    assert abs(peak-total-p.air)<.00001,(peak,total,p.air)
    assert min(amounts.values())>-1.e-7
    a=sorted(amounts.items(),key=lambda pair:-pair[1])
    return dict(pad_node=int(seed),diagonal_K_W=float(signal[seed]),power_share=p.m.options.to_board,
        start_C=p.air,peak_C=peak,part_K=dict(a),copper_K=delta,watts=s.lands['C30'],
        rise_K=total,check_K=peak-total-p.air,residual_W=err)


def run(folder,mode,h,tag,probe_only):
    source=plan.path_for(folder,mode,h,tag,'nominal')[0]
    record,_=plan.solve(folder,mode,h,tag,'nominal',plan.stamp())
    target=folder/'plug'/('attribution-'+source.name[5:])
    if not probe_only:
        case=heat.inputs(folder,tag)[0]
        with use.circuit(folder,h,mode)as (p,rows):
            method=heat.DESIGNS['leads']
            item=bank.Source(p,method,rows,'nominal','scaled')
            with patch.object(cp,'Axial',lambda *args:item):
                obs,t=cp.solve(p,case,method)
            ix=p.ids.index('C30')
            positions=p.p[ix].indices
            seed=positions[np.argmax(t[positions])]
            row=contributions(p,item,case,obs,seed)
            target.write_text(json.dumps(dict(**row,source=sha(source),code=sha(Path(__file__)),**HOLD),
                indent=1,allow_nan=False)+'\n')
    data=read(target)
    assert data['source']==sha(source) and data['code']==sha(Path(__file__))
    assert abs(data['check_K'])<1.e-5 and abs(data['peak_C']-record['result']['land_C']['C30']['peak_C'])<1.e-5
    print('pad_sources.py',mode,h,tag,data['peak_C'],list(data['part_K'].items())[:4],data['copper_K'],flush=True)


if __name__=='__main__':
    assert __debug__
    for job in sys.argv[2:]:
        if job=='--check':continue
        mode,mm,tag=job.split(':')
        run(Path(sys.argv[1])/'board',mode,float(mm),tag,'--check'in sys.argv)
        gc.collect()
