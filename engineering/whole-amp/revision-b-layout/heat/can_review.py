"""Compare C29 and C30 loss limits across the 24 review loads. No change to the supply network."""
from pathlib import Path
import sys
import json
import can_balance as b
from can_balance import model,load
from review_can_ports import CONTROL,plan,read,sha,E

OUT=E/'review-can-loss.json'
COOLING=('target','shielded')
STEPS=(1.,.5)


def model_row(mode,step,tag):
    path=E/f'review-cans-{mode}-{step:g}-{tag}.json'
    d=read(path)
    assert not d['release']and not d['hardware_verified']
    assert (mode,step,tag)==(d['mode'],d['step_mm'],d['signal'])
    assert all(sha(E.parents[1]/k)==v for k,v in d['inputs'].items())
    ref=d['circuit']
    wave=read(E/d['source'])
    assert ref['line_V']==wave['line_V']and ref['steps']==wave['steps']
    assert ref['index']==int(tag.split('-')[0])
    r=d['response']
    assert r['refs'][-4:]==['U4','U5','U6','U7']
    assert len(r['checks'])==2 and bool(r['direct'])==(tag in CONTROL)
    assert r['land_matrix_K_W']==r['response_K_W'][:2]
    if tag in CONTROL:
        assert r['direct']['difference_K']<1.e-5 and abs(r['direct']['balance_W'])<1.e-6
    x=b.terms(d,wave)
    values=b.group(x)
    assert values['maximum_K']<1.e-7 and values['max_residual_W']<1.e-9
    assert values['trials']==len(b.MODES)==162
    empty=x['initial_K']-x['theta']@x['pad0']
    assert min(empty)>0.
    assert r['share']>0. and r['share']<=1.
    args=dict(air_C=x['air'],G_W_K=x['surface_W_K'],empty_K=empty.tolist(),theta=x['theta'].tolist(),
              total_A=x['total_A'],Vmean=x['Vmean'],Vrms=x['Vrms'],initial_C=x['initial_C'].tolist(),
              pad0_W=x['pad0'].tolist(),leak_W=x['leak_W'].tolist(),reference_W=x['test_W'])
    return dict(file=path.name,stamp=sha(path),tag=tag,mode=mode,mm=step,inputs=args,
               direct=r['direct'],checks=r['checks'],circuit=ref,**values)


def summary(rows):
    assert len(rows)==24 and tuple(x['tag']for x in rows)==plan.TAGS
    out={}
    for rule in b.FORMS:
        k=lambda r:r['temperature'][rule]
        tag=max(rows,key=lambda r:k(r)['fraction'][1])
        surfaces={}
        for f in load.AIR:
            def g(v):return k(v)['air'][str(f)]
            hottest=max(rows,key=lambda v:g(v)['max_C'])
            tightest=min(rows,key=lambda v:g(v)['esr_limit'])
            surfaces[str(f)]=dict(peak=hottest['tag'],max_C=g(hottest)['max_C'],
                min_ESR=g(tightest)['esr_limit'],tightest=tightest['tag'],
                over=sum(g(v)['over']for v in rows),loads_over=sum(g(v)['over']>0 for v in rows))
        out[rule]=dict(worst=tag['tag'],required=k(tag)['fraction'],air=surfaces)
    return out


def run(grids):
    refs=plan.reference()
    results=[]
    checks=[]
    for mm in grids:
        for mode in COOLING:
            rows=[model_row(mode,mm,tag)for tag in plan.TAGS]
            plan.validate({r['tag']:r for r in rows},refs)
            checks.append(dict(step_mm=mm,mode=mode,results=summary(rows)))
            results.extend(rows)
            z=checks[-1]['results'][b.LEAK]
            print('can_review.py',mm,mode,z['worst'],round(z['required'][1],6),
                  [(round(x['max_C'],4),round(x['min_ESR'],5),x['over'])for x in z['air'].values()],flush=True)
    for r in results:
        t=r['tag']
        one=next(v for v in results if v['tag']==t)
        assert r['circuit']==one['circuit']
        for key in ('air_C','G_W_K','total_A','Vmean','Vrms','leak_W','reference_W'):
            assert r['inputs'][key]==one['inputs'][key]
    direct=[r['direct']['difference_K']for r in results if r['direct']]
    assert len(direct)==len(CONTROL)*len(grids)*len(COOLING)
    counts={str(f):sum(a['results'][rule]['air'][str(f)]['over']for a in checks for rule in b.FORMS)for f in load.AIR}
    code=[Path(__file__),*(Path(m.__file__)for m in (b,b.base,load,model,plan))]
    return dict(inputs={p.name:sha(p)for p in code},n=len(results),trials=len(results)*len(b.MODES),
         direct=len(direct),direct_difference_K=max(direct),balances_W=max(abs(c['balance_W'])for v in results for c in v['checks']),
         max_residual_W=max(r['max_residual_W']for r in results),over_by_area=counts,
         esr_ohm=list(model.ESR.values()),C29_share=list(load.SPLIT),lead_K_W=list(load.RLEAD),
         surface=list(load.AIR),reference_C=b.LIMIT,leakage_test_A=b.ICHECK,summary=checks,rows=results,
         release=False,hardware_verified=False,method='Hold each set of currents fixed. Split the combined ripple between the two cans. Replace both previous deposits with the simultaneous lead flows. Compare both case temperatures to the surface reference. A trial counts once even if both cans reach the reference.')


if __name__=='__main__':
    preview='--coarse'in sys.argv
    doc=run((1.,)if preview else STEPS)
    print('can_review.py',doc['trials'],doc['over_by_area'],doc['direct_difference_K'],doc['max_residual_W'])
    if not preview:
        if '--check'in sys.argv:assert doc==read(OUT)
        else:OUT.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
