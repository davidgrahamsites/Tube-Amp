"""Solve two reservoir surfaces from each board's signed incremental pad responses."""
from pathlib import Path
import json,sys
import numpy as np
import can_ports as test
from can_ports import plan,heat,ports,read,sha,HOLD
import can_review as review
import can_sides as sides
from can_review import b,load,model
from board_paths import L
HERE=Path(__file__).resolve().parent
OUT=HERE/'evidence'
TEMP=OUT/'reservoir.json'
PATHS=OUT/'reservoir-split.json'
STEPS=(1.,.5)


def inputs():
    code=[Path(__file__),*(Path(m.__file__)for m in (test,ports,b,b.base,load,model,review,sides,review.plan))]
    return {str(p.relative_to(L)):sha(p)for p in code}


def verified(folder,mode,mm,tag,contract):
    base=plan.path_for(folder,mode,mm,tag,'nominal')[0]
    path=base.with_name('reservoir-'+base.name[5:])
    item=read(base)
    doc=read(path)
    assert all(not data[k]for data in (doc,item)for k in HOLD)
    assert item['code']==contract and sha(base)==doc['heat_hash'] and item['fields_hash']==sha(base.with_suffix('.npz'))
    assert doc['solver']==sha(Path(ports.__file__))and doc['script']==sha(Path(test.__file__))
    for v in (doc,item):
        assert (v['mode'],v['step_mm'],v['signal'])==(mode,mm,tag)
    proof=doc['response']
    assert proof['refs'][-4:]==['U4','U5','U6','U7']
    assert proof['land_matrix_K_W']==proof['response_K_W'][:2]
    assert proof['start_C'][:2]==[item['result']['land_C'][k]['mean_C']for k in model.CANS]
    assert len(proof['checks'])==2 and bool(proof['direct'])==(tag in ports.CONTROL)
    if tag in ports.CONTROL:
        assert proof['direct']['difference_K']<1.e-5 and abs(proof['direct']['balance_W'])<1.e-6
    assert proof['injection_W']==.25
    assert max(abs(v['balance_W'])for v in proof['checks'])<1.e-6
    assert max(v['residual_W']for v in proof['checks'])<1.e-8
    src=heat.E/doc['source']
    assert sha(src)==doc['source_hash']
    assert doc['circuit']['index']==int(tag.split('-')[0])
    wave=read(src)
    assert all(wave[k]==doc['circuit'][k]for k in ('line_V','steps'))
    return path,doc,b.terms(doc,wave)


def bounds(x):
    # With all other inputs fixed, both case temperatures are affine in a common leakage current.
    # Locate the first model crossing. Keep a negative limit if ripple alone is already too high.
    assert x['Vmean']>0
    m=x['theta']
    empty=x['initial_K']-m@x['pad0']
    out={}
    for frac in load.AIR:
        worst=[]
        g=x['surface_W_K']*frac
        for (l1,l2),split,esr in sides.PARAMS:
            a=m+np.diag([l1,l2])
            amps=x['total_A']*np.array([split,1.-split])
            ripple=esr*amps**2
            inv=np.linalg.inv(np.eye(2)+g*a)
            zero=inv@(empty+a@ripple)+x['air']
            slope=inv@a@np.repeat(x['Vmean'],2)
            assert min(slope)>0
            lim=min((b.LIMIT-zero)/slope)
            assert abs(max(zero+lim*slope)-b.LIMIT)<1.e-7
            test_Q=x['test_W']+ripple
            # Independent heat balance using the solved lead flow as the unknown.
            lead=np.linalg.solve(np.eye(2)+g*a,test_Q-g*empty)
            surface=x['air']+empty+a@lead
            assert abs(max(surface)-max(zero+slope*b.ICHECK))<1.e-7
            assert np.max(abs(test_Q-lead-g*(surface-x['air'])))<1.e-9
            worst.append((float(lim),float(max(surface)),l1,l2,split,esr,float(max(zero))))
        v,s,l1,l2,f,r,baseline=min(worst)
        out[str(frac)]=dict(ceiling_uA=1.e6*v,lead_K_W=[l1,l2],C29_share=f,esr_ohm=r,
             zero_leak_C=baseline,comparison_C=s,max_C=max(t[1]for t in worst),count=len(worst))
    return out


def entry(folder,mode,mm,tag,contract):
    file,d,x=verified(folder,mode,mm,tag,contract)
    r=d['response']
    empty=x['initial_K']-x['theta']@x['pad0']
    assert min(empty)>0
    values=b.group(x)
    assert values['trials']==162 and values['maximum_K']<1.e-7 and values['max_residual_W']<1.e-9
    args=dict(air_C=x['air'],G_W_K=x['surface_W_K'],empty_K=empty.tolist(),theta=x['theta'].tolist(),
              total_A=x['total_A'],Vmean=x['Vmean'],Vrms=x['Vrms'],initial_C=x['initial_C'].tolist(),
              pad0_W=x['pad0'].tolist(),leak_W=x['leak_W'].tolist(),reference_W=x['test_W'])
    record=dict(file=file.name,stamp=sha(file),tag=tag,mode=mode,mm=mm,inputs=args,circuit=d['circuit'],
        direct=r['direct'],checks=r['checks'],slope=bounds(x),**values)
    side=sides.compare(record)
    for scale,name in [('0.5','half'),('1.0','full')]:
        assert abs(record['slope'][scale]['max_C']-side['cases'][b.LEAK][name]['max_C'])<1.e-7
    return record,side


def compute(folder,modes):
    key=plan.stamp()
    rows=[]
    pair=[]
    groups=[]
    files=inputs()
    assert len(review.plan.TAGS)==24 and set(ports.FIRST)==set(review.plan.TAGS)
    for h,mode in modes:
        subset=[]
        for tag in review.plan.TAGS:
            row,second=entry(folder,mode,h,tag,key)
            subset.append(row)
            pair.append(second)
        ref=review.summary(subset)
        report=ref[b.LEAK]
        print('reservoir.py',mode,h,report['worst'],report['required'][1],
            [(k,v['max_C'],v['over'])for k,v in report['air'].items()],flush=True)
        groups.append(dict(mode=mode,step_mm=h,results=ref))
        rows.extend(subset)
    assert key==plan.stamp()and files==inputs()
    direct=[r['direct']['difference_K']for r in rows if r['direct']]
    assert len(direct)==len(ports.CONTROL)*len(modes)
    for tag in review.plan.TAGS:
        group=[r for r in rows if r['tag']==tag]
        assert all(q['circuit']==group[0]['circuit']for q in group)
        assert all(q['inputs'][k]==group[0]['inputs'][k]for q in group
               for k in ('Vmean','Vrms','total_A','leak_W','reference_W','G_W_K'))
    common=dict(inputs=files,assembly=key,**HOLD)
    out=dict(**common,rows=rows,groups=groups,direct=len(direct),direct_difference_K=max(direct),
        n=len(rows),trials=len(rows)*len(b.MODES),limit_C=b.LIMIT,test_uA=b.ICHECK*1.e6,
        ceiling_trials=len(rows)*len(load.AIR)*len(sides.PARAMS))
    if len(modes)==1:return out,None
    split={**sides.overview(pair),**common}
    assert out['trials']==15552 and split['trials']==77760 and out['ceiling_trials']==23328
    return out,split


def save(path,obj,verify):
    string=json.dumps(obj,allow_nan=False,separators=(',',':'),sort_keys=True)+'\n'
    if not verify:path.write_text(string)
    assert path.read_text()==string


if __name__=='__main__':
    assert __debug__
    options=[(h,mode)for h in STEPS for mode in review.COOLING]
    if '--target'in sys.argv:options=[(.5,'target')]
    a,c=compute(Path(sys.argv[1])/'board',options)
    if c:
        save(TEMP,a,'--check'in sys.argv)
        save(PATHS,c,'--check'in sys.argv)
        print('reservoir.py',a['trials'],c['trials'],a['ceiling_trials'])
