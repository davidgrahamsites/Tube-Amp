"""Match direct return-filter trials by actual physical legs, trim and circuit. Keep repeat solves visible."""
import json
from pathlib import Path
import sys
import numpy as np
import cross_test as cross
import mean_test as mean
from cross_test import top,v,sha,read,grid,trial,E
import case_budget as draw

OUT=E/'pair-full.json'
INPUTS={'spread':top.OUT,'mean':mean.OUT,'selection':cross.OUT}


def requests(label):
    if label=='spread':return top.requests()
    if label=='mean':return (q for q,x in mean.jobs())
    if label=='selection':return (q for q,x in cross.jobs())
    raise ValueError(label)


def same(r,q):
    return np.max(np.abs(np.array(r)-np.array(q)))<1.e-9


def compare(groups):
    refs={r['case']:r for r in grid.anchors()[0]}
    used={}
    all_rows=[]
    seen={}
    for label in groups:
        doc=read(INPUTS[label])
        assert not doc['release']and not doc['hardware_verified']
        assert doc['source']==sha(trial.FULL) and doc['generator']==v.inputs()
        for n,(q,item)in enumerate(zip(requests(label),doc['rows'],strict=True),1):
            rec=item['record']
            assert rec['request']==q and q['parent']==doc['source'] and rec['case']==q['anchor']
            assert q['steps']==2400 and q['hz']==20000 and trial.check(rec)==item['load']
            ref=refs[q['anchor']]
            for key,value in ref['request'].items():
                if key not in ('L_uH','C_nF'):assert q[key]==value
            x=cross.predictions(ref,q['legs'])
            if 'linear'in item:
                for key,num in x.items():assert abs(num-item['linear'][key])<1.e-9
            w=item['load']
            delta=w['voltage_Vpk']-x['Vpk']
            key=f'{label}-{n:02d}'
            stamp=rec['fit']['transient']
            row=dict(id=key,group=label,index=n,case=q['anchor'],legs=q['legs'],family=q['family'],
                     specimen=q.get('specimen'),side=q['side'],ratio=q.get('multiple'),average=q.get('average'),
                     stamp=stamp,load=w,estimate=x,residual_V=delta,changed=(w['margin_V']<0)!=(x['margin_V']<0),
                     repeat=None)
            if stamp in seen:
                old=seen[stamp]
                assert same(old['legs'],q['legs'])and old['case']==q['anchor']
                assert rec['fit']==used[old['id']]['fit']
                assert abs(w['voltage_Vpk']-old['load']['voltage_Vpk'])<1.e-6
                row['repeat']=old['id']
            else:
                used[key]=rec
                seen[stamp]=row
            all_rows.append(row)
    assert len(used)==len(seen)
    return all_rows,used


def group(rows):
    return dict(tests=len(rows),pass_count=sum(x['load']['margin_V']>=0 for x in rows),
        max_abs_V=max(abs(x['residual_V'])for x in rows),minimum_V=min(x['load']['margin_V']for x in rows),
        verdict_changes=[x['id']for x in rows if x['changed']],members=[x['id']for x in rows])


def summarize(labels):
    rows,kept=compare(labels)
    unique=[x for x in rows if not x['repeat']]
    totals={k:group([x for x in rows if x['group']==k])for k in labels}
    pairs={}
    if 'selection'in labels:
        for name,values in cross.PARTS.items():
            same_parts=[r for r in unique if same(r['legs'],values)]
            same_parts.sort(key=lambda x:x['case'])
            assert len(same_parts)==(18 if name=='product2'else 2),(name,len(same_parts))
            a=[x for x in same_parts if x['case'].startswith('1000-0.7-')]
            assert [z['side']for z in a]==[0,1]
            pairs[name]=dict(parts=list(values),limiting=[r['id']for r in a],all=group(same_parts))
        ids=pairs['product2']['all']['members']
        selected=draw.summary({k:kept[k]for k in ids})
    else:selected=None
    paths=[INPUTS[k]for k in labels]+[trial.FULL,top.direct.OUT,Path(__file__),*(Path(q.__file__)for q in (top,mean,cross,draw))]
    return dict(inputs={p.name:sha(p)for p in paths},totals=totals,all=group(rows),distinct=group(unique),
        comparisons=pairs,budget=draw.summary(kept),product2=selected,rows=rows,release=False,hardware_verified=False,
        method='Recompute the small-signal estimate after gain correction. Compare the measured output of each full circuit simulation with that estimate. Count an identical transient deck only once in the supply calculation. Cross the capacitor locations while holding the same inductor values. Preserve the winding and switch assumptions for each response edge.')


if __name__=='__main__':
    pilot='--pilot'in sys.argv
    keys=[name for name,f in INPUTS.items()if f.exists()]if pilot else list(INPUTS)
    doc=summarize(keys)
    if not pilot:
        assert doc['all']['tests']==49
        if '--check'in sys.argv:assert read(OUT)==doc
        else:OUT.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    for k,x in doc['totals'].items():print('paired_levels.py',k,x['tests'],x['pass_count'],x['max_abs_V'],x['verdict_changes'])
    print('unique',doc['distinct']['tests'],'repeats',[(z['id'],z['repeat'])for z in doc['rows']if z['repeat']])
    if doc['product2']:print('X2',doc['product2']['worst']['peak'])
