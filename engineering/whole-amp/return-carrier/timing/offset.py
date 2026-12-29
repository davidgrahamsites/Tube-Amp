"""Apply the observed bridge change to a board fit. Never treat the estimate as a switched measurement."""
from pathlib import Path
import json,sys
import numpy as np
import center as c
from center import m,read,sha,HERE,E
PRIOR=m.R/'evidence/fitted-switching.json'
OUT=E/'offset.json'
GRID=np.arange(-250,301,dtype=float)/100
GROUP={'all':c.SET,'drawn':('bare','center','masked'),'low':('lighter',),'high':('heavier',)}


def limits(member,reference,held,prior):
    lo,hi=reference['result']['limits_V']
    side=member-1
    assert side in (0,1)
    baseline=held[side]['results']['minimum']
    bound=baseline['peak_V']
    assert abs(baseline['margin_V']-(bound-lo if not side else hi-bound))<1.e-8
    switches=[]
    averages=[]
    for row in prior['cases']:
        if row['key']!=('bound-low' if not side else 'bound-high'):
            continue
        assert row['request']==reference['request']
        base=row['average']['levels_Vpk']
        assert len(base)==5 and abs(base[-1]-reference['result']['minimum']['peak_V'])<.0001
        averages.extend(base)
        for key in ['pulse','refined']:
            if not row[key]:continue
            spec=row[key]
            pulse=spec['reading']['levels_Vpk']
            assert len(pulse)==len(base)
            # The long result belongs to the averaged bridge. Scale its high limit using the
            # earlier cycle ratios. Use the direct low startup readings to keep early minima.
            for j,(x,y) in enumerate(zip(base,pulse,strict=True),14):
                switches.append(dict(khz=row['khz'],ns=spec['meta']['ns'],observed_cycle=j,
                    before=x,after=y,ratio=y/x,reference_V=(y if not side else bound*y/x)))
    assert len(switches)==20
    a=max([bound,*averages]) if side else min([bound,*averages])
    p=(max if side else min)(switches,key=lambda s:s['reference_V'])
    return dict(average_V=a,pulse_V=p['reference_V'],both_V=(max if side else min)(a,p['reference_V']),
                edge=p,all_ratios=switches,band=[lo,hi])


def score(candidate,assembly,held,branches,offset,edge):
    df,dg=offset
    pred=c.prediction(assembly,held,branches,[df,dg+candidate])
    ratio=pred['estimate_V']/pred['input_V']
    lo,hi=edge['band']
    return {k:min(edge[k+'_V']*ratio-lo,hi-edge[k+'_V']*ratio) for k in ('average','pulse','both')}


def run(work):
    doc,assemblies,held=c.records(work)
    prior=read(PRIOR)
    assert prior['inputs'] and not prior['hardware_verified'] and not prior['release']
    limits_by_side=[limits(i+1,r,held,prior)for i,r in enumerate(assemblies[:2])]
    records=read(c.OUT)
    goal=doc['fit'][0]
    assert goal['goal_pF']==[1200.,784.] and records['table'][0]['goal_pF']==goal['goal_pF']
    scores={}
    for i,(assembly,edge) in enumerate(zip(assemblies[:2],limits_by_side,strict=True),1):
        for k in c.SET:
            caps=c.ports(doc,k)
            values=[score(dx,assembly,held,caps,goal['common_adjust_pF'],edge) for dx in GRID]
            for name in ('average','pulse','both'):
                scores[i,k,name]=np.array([row[name] for row in values])
    def worst(keys,name):
        candidates=[(i,k) for i in (1,2) for k in keys]
        stack=np.array([scores[i,k,name] for i,k in candidates])
        return np.min(stack,axis=0),candidates,np.argmin(stack,axis=0)
    def at(keys,index):
        data={}
        df,dg=goal['common_adjust_pF']
        for objective in ('average','pulse','both'):
            a,p,t=worst(keys,objective)
            i,k=p[t[index]]
            data[objective]=dict(member=i,model=k,margin_V=float(a[index]))
        return dict(increment_pF=float(GRID[index]),adjust_pF=[df,float(dg+GRID[index])],worst=data)
    result={}
    for group,keys in GROUP.items():
        ref=np.where(GRID==records['selected']['increment_pF'])[0].item()
        out={'existing':at(keys,ref)}
        for name in ('average','pulse','both'):
            margin,_,_=worst(keys,name)
            chosen=int(np.argmax(margin))
            assert 0<chosen<len(GRID)-1
            out[name]=at(keys,chosen)
        result[group]=out
    return dict(conditions=limits_by_side,groups=result,samples=len(GRID),pitch_pF=.01,
          source={p.name:sha(p)for p in (Path(__file__),PRIOR,c.FIELDS,c.OUT,Path(c.__file__))},
          pulse_estimate_only=True,hardware_verified=False,operation_authorized=False,release=False)


if __name__=='__main__':
    assert __debug__
    summary=run(Path(sys.argv[1]))
    if '--check' not in sys.argv:
        OUT.write_text(json.dumps(summary,indent=1,allow_nan=False)+'\n')
    assert read(OUT)==summary
    for k,x in summary['groups'].items():
        for target,z in x.items():
            print('offset.py',k,target,z['increment_pF'],[round(t['margin_V'],6)for t in z['worst'].values()])
