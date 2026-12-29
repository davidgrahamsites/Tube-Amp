"""Check whether equal combined case conductance is enough when the nearby surfaces differ."""
from itertools import product
from pathlib import Path
import sys
import json
import numpy as np
import can_review as rev
from can_review import b,load,model,E,read,sha

SCENES={'uniform':(.75,.75),'less_C29':(.5,1.),'less_C30':(1.,.5),'full':(1.,1.),'half':(.5,.5)}
OUT=E/'review-can-sides.json'
PAIRS=tuple(product(load.RLEAD,repeat=2))
PARAMS=tuple(product(PAIRS,load.SPLIT,model.ESR.values()))


def vector(x,rule,path):
    theta=np.array(x['theta'])
    empty=np.array(x['empty_K'])
    lead=np.array([k[0]for k in PARAMS])
    fraction=np.array([k[1]for k in PARAMS])
    esr=np.array([k[2]for k in PARAMS])
    amps=x['total_A']*np.stack((fraction,1.-fraction),axis=1)
    leak=x['reference_W'] if rule==b.LEAK else np.array(x['leak_W'])
    loss=leak+amps**2*esr[:,None]
    matrix=theta+np.eye(2)[None,:,:]*lead[:,None,:]
    g=x['G_W_K']*np.array(path)
    assert np.all(g>0)and matrix.shape==(81,2,2)
    # Solve for lead power. Use a surface temperature equation as the independent control.
    k=np.eye(2)+g[:,None]*matrix
    q=np.linalg.solve(k,(loss-empty*g)[:,:,None])[:,:,0]
    pads=empty+q@theta.T
    surface=pads+lead*q
    identity=np.eye(2)+matrix*g
    t=np.linalg.solve(identity,empty[:,None]+matrix@loss[:,:,None])[:,:,0]
    err=float(abs(q+surface*g-loss).max())
    assert err<1.e-10 and float(abs(surface-t).max())<1.e-8
    assert np.all(np.isfinite(surface)) and np.min(surface)>0
    return dict(pad_C=pads+x['air_C'],case_C=surface+x['air_C'],current_A=amps,
             lead_W=q,air_W=surface*g,heat_W=loss),err


def side_limit(x,side):
    # Keep the other surface at full conductance. Test the worst sampled electrical and lead choices.
    def peak(amount):
        a=np.ones(2)
        a[side]=amount
        vals,_=vector(x,b.LEAK,a)
        return float(np.max(vals['case_C']))
    lo,hi=.01,1.
    assert peak(lo)>=b.LIMIT>peak(hi)
    for step in range(24):
        mid=(lo+hi)/2
        if peak(mid)>=b.LIMIT:lo=mid
        else:hi=mid
    return [lo,hi]


def compare(row):
    x=row['inputs']
    equal=[j for j,(r,s,e)in enumerate(PARAMS)if r[0]==r[1]]
    result={}
    check=0.
    residual=0.
    for rule in b.FORMS:
        scenarios={}
        for name,profile in SCENES.items():
            out,err=vector(x,rule,profile)
            residual=max(residual,err)
            values=out['case_C']
            index,side=np.unravel_index(np.argmax(values),values.shape)
            lead,split,esr=PARAMS[index]
            high=float(values[index,side])
            over=int(sum(values.max(axis=1)>=b.LIMIT))
            if name in ('full','half'):
                ref=row['temperature'][rule]['air'][str(profile[0])]
                matched=values[equal].max(axis=1)
                check=max(check,abs(float(np.max(matched))-ref['max_C']))
                assert check<1.e-8 and (matched>=b.LIMIT).sum()==ref['over']
            scenarios[name]=dict(lead_K_W=list(lead),C29_fraction=split,esr_ohm=esr,
                limit_part=model.CANS[side],max_C=high,over=over,max_by_can_C=values.max(axis=0).tolist(),
                **{k:v[index].tolist()for k,v in out.items()})
        assert scenarios['full']['over']==0
        result[rule]=scenarios
    return dict(file=row['file'],stamp=row['stamp'],mm=row['mm'],signal=row['tag'],mode=row['mode'],
        cases=result,agreement_K=check,residual_W=residual,
        single_can_minimum=[side_limit(x,j)for j in range(2)])


def overview(items):
    assert all(abs(sum(SCENES[k])-1.5)<1.e-12 for k in ('uniform','less_C29','less_C30'))
    totals=[]
    for mode in rev.COOLING:
        for grid in sorted({r['mm']for r in items},reverse=True):
            rows=[r for r in items if r['mode']==mode and r['mm']==grid]
            assert len(rows)==24
            worst={}
            for name in SCENES:
                value=lambda v:v['cases'][b.LEAK][name]
                peak=max(rows,key=lambda v:value(v)['max_C'])
                worst[name]=dict(peak_C=value(peak)['max_C'],peak_tag=peak['signal'],
                      over=sum(value(r)['over']for r in rows),loads_over=sum(value(r)['over']>0 for r in rows))
            limits=[max(r['single_can_minimum'][k][1]for r in rows)for k in range(2)]
            totals.append(dict(grid_mm=grid,mode=mode,by_path=worst,minimum=limits))
            print('can_sides.py',grid,mode,[round(v['peak_C'],4) for v in worst.values()],
                  [round(x,6)for x in limits],flush=True)
    count=len(PARAMS)*len(b.FORMS)*len(items)
    return dict(trials=len(SCENES)*count,paths={k:list(p)for k,p in SCENES.items()},
        summary=totals,rows=items,worst_error_W=max(r['residual_W']for r in items),
        maximum_difference_K=max(r['agreement_K']for r in items),
        release=False,hardware_verified=False,
        method='Hold the combined surface conductance at 1.5 times the full single case estimate for the first three paths. Use separate thermal resistances at C29 and C30. Retain the original rail currents. Verify full and half conductance on equal leads. Count each pair once in a path.')


if __name__=='__main__':
    preview='--coarse'in sys.argv
    if preview:
        doc=rev.run((1.,))
    else:
        doc=read(rev.OUT)
        assert doc['n']==96 and not doc['release']and not doc['hardware_verified']
    values=overview([compare(row)for row in doc['rows']])
    if not preview:
        values['inputs']={p.name:sha(p)for p in [rev.OUT,Path(__file__),Path(rev.__file__)]}
        if '--check'in sys.argv:assert read(OUT)==values
        else:OUT.write_text(json.dumps(values,indent=1,allow_nan=False)+'\n')
