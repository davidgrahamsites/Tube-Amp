"""Locate a single C7–C9 setting across five stack assumptions, using the full cold-trim ratio."""
from pathlib import Path
import sys,json
from functools import lru_cache
import numpy as np
import design_d as d
from design_d import ad,sha,read,offset,m,ports
STEPS=range(-250,301)
MATERIAL=offset.c.SET


def estimate(reference,edge,option,branches,setting):
    """Recalculate the cold trim. Preserve the original reference gain and drift directions."""
    q=reference['request']
    original=reference['fit']
    member=reference['member']
    i=q['side']
    cold=original['corner']['before']
    hot=original['corner']['after']
    case=d.pair(option,q['hz'],q['Cg_pF'])[i]
    at_start=abs(ad.response(1000,case['before'],branches,setting)/ad.response(1000,cold,{}))
    working=abs(ad.response(20000,case['after'],branches,setting)/ad.response(20000,hot,{}))
    gain=1.+46000./original['initial_leg_ohm']
    leg=46000./(gain/at_start-1.)
    trim=leg-9100.
    assert 110.6<trim<4359.4
    sign=2*i-1
    final=9100*(1-sign*.0006)+trim*(1-sign*.006)
    ratio=working*(1.+original['rf_ohm']/final)/(1.+original['rf_ohm']/original['final_leg_ohm'])
    assert .97<ratio<1.03
    lo,hi=edge['band']
    v={k:float(ratio*edge[k+'_V'])for k in ('average','pulse','both')}
    return dict(member=member,trim_ohm=float(trim),voltage=v,margin_V=min(v['both']-lo,hi-v['both']))


def scan(doc,inputs,edges,option):
    cf,cg=doc['fit'][0]['common_adjust_pF']
    models={key:ports(doc,key)for key in MATERIAL}
    @lru_cache(maxsize=None)
    def table(i):
        step=[cf,cg+i/100.]
        return [dict(model=k,**estimate(a,edge,option,model,step))for k,model in models.items()
                for a,edge in zip(inputs,edges,strict=True)]
    out={}
    for group,keys in offset.GROUP.items():
        def at(i):
            records=[row for row in table(i)if row['model']in keys]
            return min(records,key=lambda r:r['margin_V'])
        values=np.array([at(i)['margin_V']for i in STEPS])
        j=int(np.argmax(values))
        assert 0<j<len(values)-1
        assert np.all(np.diff(values[:j])>0) and np.all(np.diff(values[j+1:])<0)
        best=STEPS[j]
        good=np.flatnonzero(values>=0)
        zone=None if not len(good)else [784.+cg+STEPS[x]/100. for x in (good[0],good[-1])]
        out[group]=dict(offset_pF=[cf,cg+best/100],banks_pF=[1200.+cf,784.+cg+best/100.],
            margin_V=float(values[j]),tightest=at(best),settings_within=len(good),acceptable_pF=zone,
            comparisons=[row for row in table(best)if row['model']in keys])
    return dict(option=option,initial=d.grade(option),grades_ppm_K=[10]*4,groups=out)


def report(work):
    doc,ordered,held=d.records(work)
    older=read(offset.PRIOR)
    limits=[offset.limits(i+1,row,held,older)for i,row in enumerate(ordered[:2])]
    assert limits==read(d.RECORD)['conditions']
    records=[]
    for k in d.OPTIONS:
        row=scan(doc,ordered[:2],limits,k)
        records.append(row)
        x=row['groups']['all']
        print('search_d.py',k,[round(v,5)for v in x['banks_pF']],round(1000*x['margin_V'],3),
              x['settings_within'],'drawn',round(1000*row['groups']['drawn']['margin_V'],3),flush=True)
    files=[Path(__file__),offset.PRIOR,*(work/'grade-set'/f'g{i:02}-20000.json'for i in (1,2)),
           *(m.R/'evidence'/f'held-bound-{k}-600-720.json' for k in ('low','high'))]
    return dict(trials=len(records)*len(STEPS),steps_per_grade=len(STEPS),models=list(MATERIAL),
          estimated_only=True,limits=limits,entries=records,voltage_band=d.BAND,
          sources={**d.inputs(),**{p.name:sha(p)for p in files}},**d.CLAIMS)


if __name__=='__main__':
    assert __debug__
    result=report(Path(sys.argv[1]))
    if '--check' not in sys.argv:d.TABLE.write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    assert result==read(d.TABLE)
