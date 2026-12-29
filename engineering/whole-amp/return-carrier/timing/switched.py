"""Run a cold-calibrated PCB case through the existing pulse drive and native receiving deck."""
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
import json,sys
import numpy as np
import common as c
from common import b,read,sha,rm,HERE
from fit_model import drive as f
import fit_review as review

CODE={**f.STAMP,**{p.name:sha(p) for p in (Path(__file__),Path(c.__file__),Path(review.__file__))}}
CARRIER={1:376,2:424}
LABEL={1:'heavier',2:'lighter'}


def configuration(work,choice):
    inputs,doc,data=c.identify(work)
    if choice=='fixed':
        return {**inputs,**CODE},doc,data['table']
    assert choice.replace('-','').isalnum()
    file=HERE/'evidence'/(choice+'-banks.json')
    item=read(file)
    assert item['table_source']==sha(c.cal.OUT) and not item['release'] and not item['hardware_verified']
    table=deepcopy(data['table'])
    for entry in table:
        i=entry['goal_pF'][1]
        if str(i) in item['offset_pF']:
            a=item['offset_pF'][str(i)]
            assert len(a)==2 and max(abs(x) for x in a)<8
            entry['adjustment_pF']=a
            entry['banks_pF']=[x+y for x,y in zip(entry['goal_pF'],a,strict=True)]
    return {**inputs,**CODE,file.name:sha(file)},doc,table


def run(work,spec,verify):
    choice,model,number,freq,step=spec.split(':')
    member,khz,ns=map(int,(number,freq,step))
    assert 1<=member<=18 and khz in (376,400,424) and ns in (5,10)
    code,doc,table=configuration(work,choice)
    key=f'{choice}-{model}-{member}'
    out=work/'board-pulses'
    assert HERE.parents[3] not in out.resolve().parents
    out.mkdir(exist_ok=True)
    (q,fit,deck),pcb=c.design(work,doc,table,model,member)
    assert q['hz']==20000 and rm.fixture_hash(deck)==fit['transient']
    root=out/key
    raw=root.with_suffix('.npz')
    source=root.with_suffix('.json')
    params=dict(key=key,code=code,request=q,fit=fit,pcb=pcb,fixture=fit['transient'],
                limits=f.h.LIMITS,hardware_verified=False,release=False,operation_authorized=False)
    if not verify and not source.exists():
        print('switched.py reference',key,fit['transient'][:16],pcb['offset_pF'],flush=True)
        t,w=f.h.capture(deck,2400,18)
        np.savez_compressed(raw,t=t,**w)
        root.with_suffix('.cir').write_text(deck)
        source.write_text(json.dumps(dict(params,trace=sha(raw)),allow_nan=False)+'\n')
    meta=read(source)
    assert meta==json.loads(json.dumps(dict(params,trace=sha(raw)),allow_nan=False))
    def frozen(path):
        assert path==root and path.with_suffix('.cir').read_text()==deck
        with np.load(raw,allow_pickle=False) as z:w={k:z[k] for k in z.files}
        t=w.pop('t')
        assert t[0]==0. and abs(t[-1]-.0009)<1.e-10 and np.all(np.diff(t)>0)
        assert all(v.shape==t.shape and np.isfinite(v).all() for v in w.values())
        return meta,deck,t,w
    _,_,t,w=frozen(root)
    level=f.currents.window(t,w,q,deck)
    assert level['worst_cycle_balance_W']<.00015
    def stem(dir,label,hz,dt):
        assert dir==work and label==key and hz==khz and dt==ns
        return out/f'pwm-{label}-{hz}-{dt}'
    with patch.object(f.full,'base',stem),patch.object(f.source,'base',lambda *_:root),patch.object(f.source,'load',frozen),\
         patch.object(f.full,'fixture',f.aligned.aligned),patch.object(f.full,'CODE',code):
        f.full.test(work,key,khz,ns,verify)
    with patch.object(f,'base',stem),patch.object(f,'STAMP',code):
        row=review.sample(work,key,meta,deck,khz,ns)
    values=row['reading']['levels_Vpk']
    lo,hi=f.h.LIMITS
    margin=min(min(x-lo,hi-x) for x in values)
    result=dict(key=key,reference=meta,average=level,pulse=row,margin_V=margin,khz=khz,step_ns=ns,
                worst_cycle=14+int(np.argmin([min(x-lo,hi-x)for x in values])),
                release=False,hardware_verified=False,operation_authorized=False)
    record=out/f'result-{key}-{khz}-{ns}.json'
    if not verify:record.write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')
    assert read(record)==json.loads(json.dumps(result,allow_nan=False))
    print('switched.py verified',spec,level['levels_Vpk'][-1],values[-1],margin,flush=True)


if __name__=='__main__':
    assert __debug__
    for job in sys.argv[2:]:
        if job!='--check':run(Path(sys.argv[1]),job,'--check' in sys.argv)
