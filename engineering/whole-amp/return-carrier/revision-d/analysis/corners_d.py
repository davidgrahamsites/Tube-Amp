"""Independent 4 × 4 nodal check of the 20 kHz selection over the full post-trim error grid."""
from pathlib import Path
from itertools import product
import sys,json
import numpy as np
import design_d as d
from design_d import ad,sha,read,ports
OUT=d.E/'corners.json'
NAMES=('ACIN','DIV','SUM_LP','LP_IN')
START=np.array(list(product((-1,1),repeat=9)))
END=np.insert(np.array(list(product((-1,1),repeat=8))),7,0,axis=1)


def spread(option):
    # Use the same absolute capacitance budgets as the two fitted trials.
    v=np.array(ad.nominal(784.))
    room=np.array([*d.grade(option),.05,.0005,.0005,.20,.05])
    change=np.array([.0006]*4+[.02,.0018,.0018,0.,.02])
    return v*(1+START*room),v*change*END


def response(hz,parts,links,delta):
    s=2j*np.pi*hz
    c=np.zeros((4,4))
    for (a,b),v in links.items():
        for key,other in [(a,b),(b,a)]:
            if key not in NAMES:continue
            idx=NAMES.index(key)
            c[idx,idx]+=v*1.e-12
            if other in NAMES:c[idx,NAMES.index(other)]-=v*1.e-12
            if other=='EQ_OUT':c[idx,3]-=v*1.e-12
    r3,r4,r5,r6,ci,cf,cg,chip,co=parts.T
    a,b,f,g=1./r3,1./r4,1./r5,1./r6
    y=np.broadcast_to(s*c,(len(parts),4,4)).copy()
    y[:,0,0]+=s*ci+a
    y[:,0,1]-=a
    y[:,1,0]-=a
    y[:,1,1]+=a+b+f
    y[:,1,2]-=f
    y[:,2,1]-=f
    y[:,2,2]+=f+g+s*(cf+delta[0]*1.e-12)
    y[:,2,3]-=g+s*(cf+delta[0]*1.e-12)
    y[:,3,2]-=g
    y[:,3,3]+=g+s*(cg+delta[1]*1.e-12)
    source=np.zeros((len(parts),4,1),complex)
    source[:,0,0]=s*ci
    z=np.linalg.solve(y,source)[:,3,0]*chip/(chip+1/(s*co))
    assert np.isfinite(z).all()
    return z


def test():
    base,drift=spread('catalog')
    states=np.concatenate((base,(base[::2]+drift)))
    doc=read(d.FIELDS)
    cases=0
    for hz in (20,1000,20000):
        for model in ('bare','masked','heavier','lighter',None):
            links=ports(doc,model)if model else {}
            offset=[-1.384,-4.03]if model else [0.,0.]
            actual=response(hz,states,links,offset)
            expected=[ad.response(hz,row,links,offset)for row in states]
            np.testing.assert_allclose(actual,expected,rtol=4.e-14,atol=5.e-16)
            if not model:
                ideal=d.grades.g.e.transfer(hz,states.T.copy())
                np.testing.assert_allclose(np.abs(actual),ideal,rtol=4.e-14,atol=1.e-15)
            cases+=len(states)
    return cases


def check_grid(choice,model,setting,links,compound=False):
    base,drift=spread(choice)
    if compound:
        variants=drift[None,:,:]*np.broadcast_to(np.ones_like(base)[:,None,:],(512,1,9))
        variants[:,:,:4]*=base[:,None,:4]/np.array(ad.nominal(784.))[:4]
    else:variants=np.broadcast_to(drift[None,:,:],(len(base),len(drift),9))
    cold=np.abs(response(1000,base,links,setting))
    search=[]
    for i in range(0,len(base),32):
        states=(base[i:i+32,None,:]+variants[i:i+32,:,:]).reshape(-1,9)
        hot=abs(response(20000,states,links,setting)).reshape(-1,256)
        search.append(hot/cold[i:i+32,None])
    ratios=np.concatenate(search,axis=0)
    assert ratios.shape==(512,256)
    extrema=[]
    for side,fn in enumerate((np.argmin,np.argmax)):
        ix,iy=np.unravel_index(fn(ratios),ratios.shape)
        before=base[ix]
        after=before+variants[ix,iy]
        ref=d.pair(choice,20000,784.)[side]
        selected=abs(ad.response(20000,ref['after'],links,setting)/ad.response(1000,ref['before'],links,setting))
        value=float(ratios[ix,iy])
        full=abs(ad.response(20000,after,links,setting)/ad.response(1000,before,links,setting))
        assert abs(full-value)<1.e-13
        extrema.append(dict(side=side,before=before.tolist(),after=after.tolist(),initial_index=int(ix),change_index=int(iy),
            selected=float(selected),full=value,delta_ppm=float((value/selected-1)*1.e6),
            same_initial=bool(np.allclose(before,ref['before'],rtol=1.e-12,atol=0)),
            same_hot=bool(np.allclose(after,ref['after'],rtol=1.e-12,atol=0))))
    return dict(model=model,setting_pF=setting,ppm_on_installed=compound,cases=int(ratios.size),ends=extrema)


def main():
    references=test()
    print('corners_d.py reference',references,flush=True)
    doc=read(d.FIELDS)
    table=read(d.TABLE)
    assert all(table['sources'][key]==sha for key,sha in d.inputs().items())
    results=[]
    for row in table['entries']:
        choice=row['option']
        for comp in [False,True]:
            selected=row['groups']['all']['offset_pF']
            group=[check_grid(choice,k,selected,ports(doc,k),comp) for k in table['models']]
            worst=max(abs(e['delta_ppm'])for r in group for e in r['ends'])
            results.append(dict(choice=choice,checks=group,largest_ppm=worst,compound=comp))
            print('corners_d.py',choice,comp,worst,flush=True)
    count=sum(r['cases']for g in results for r in g['checks'])
    assert count==6553600
    report=dict(board='T05-D',checked=count,reference_checks=references,results=results,
        sources={**d.inputs(),d.TABLE.name:sha(d.TABLE),Path(__file__).name:sha(Path(__file__))},
        ideal_follower=True,**d.CLAIMS)
    if '--check' not in sys.argv:OUT.write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    assert report==read(OUT)
    print('corners_d.py verified',count)


if __name__=='__main__':
    assert __debug__
    main()
