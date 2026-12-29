"""Compare R5 drift and initial resistor selection, using the same 20 kHz band."""
from pathlib import Path
from itertools import product
import json,sys
import numpy as np
import center as c
from center import m,read,sha,HERE,E
import grades as g

OPTIONS={
 'existing':(25,[1.,1.,1.,1.]),
 'R6 only':(25,[1.,1.,1.,.5]),
 'R5 only':(10,[1.,1.,1.,1.]),
 'both':(10,[1.,1.,1.,.5]),
 'selected R5':(10,[1.,1.,.5,.5]),
 'selected R6':(10,[1.,1.,1.,.25]),
 'selected 0.05':(10,[.5,.5,.5,.5]),
 'selected 0.025':(10,[.25,.25,.25,.25]),
 'selected 0.01':(10,[.1,.1,.1,.1])}
OUT=E/'resistor-screen.json'


def design(option,freq,cg):
    ppm,per_mille=OPTIONS[option]
    nominal=np.array(c.ad.nominal(cg))
    tol=np.array([*[z*.001 for z in per_mille],.05,.0005,.0005,.2,.05])
    delta=np.array([.0006,.0006,ppm*1.e-6*60,.0006,.02,.0018,.0018,0,.02])
    init=nominal*(1.+np.array(list(product((-1,1),repeat=9)))*tol)
    therm=np.insert(np.array(list(product((-1,1),repeat=8))),7,0,axis=1)*delta*nominal
    final=init[:,None,:]+therm[None,:,:]
    ratio=g.e.transfer(freq,final.transpose(2,0,1))/g.e.transfer(1000,init.T)[:,None]
    assert ratio.size==131072
    records=[]
    for i,func in enumerate((np.argmin,np.argmax)):
        ix,iy=np.unravel_index(func(ratio),ratio.shape)
        r=dict(before=init[ix].tolist(),after=final[ix,iy].tolist(),proxy=float(ratio[ix,iy]))
        if option=='existing':
            baseline=g.ends('three',freq,1200.,cg)[i]
            for k in r:np.testing.assert_allclose(r[k],baseline[k],rtol=1.e-12,atol=0)
        records.append(r)
    return records


def study():
    original=g.ends('three',20000,1200.,784.)
    prior=read(E/'offset.json')
    out=[]
    for option,(ppm,per_mille) in OPTIONS.items():
        pair=design(option,20000,784.)
        delta=[(p['proxy']/q['proxy']-1) for p,q in zip(pair,original,strict=True)]
        v=[(v0['both_V']*r) for v0,r in zip(prior['conditions'],delta,strict=True)]
        shifts=prior['groups']['all']['both']['worst']
        credit=[shifts[k]['margin_V']+v[x['member']-1]*(3-2*x['member']) for k,x in shifts.items() if k!='both']
        out.append(dict(choice=option,R5_ppm_K=ppm,initial_percent=[v/10. for v in per_mille],ratios=delta,
                   change_V=v,min_estimated_V=min(credit),cases=pair))
    return dict(options=out,conditions_per_option=131072,reference='T05-C input copper and earlier switching ratio estimates',
        geometry_recomputed=False,hardware_verified=False,release=False,operation_authorized=False,
        sources={p.name:sha(p)for p in (Path(__file__),Path(g.__file__),E/'offset.json',Path(c.ad.__file__))})


if __name__=='__main__':
    assert __debug__
    result=study()
    if '--check' not in sys.argv:OUT.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert read(OUT)==result
    for row in result['options']:
        print(row['choice'],[round(v*1.e3,2)for v in row['change_V']],round(row['min_estimated_V']*1000,2))
