"""Review fitted winding and capacitor cases with fixed trim. Never infer a physical winding from resistance alone."""
from pathlib import Path
import json
import sys
from fitted_thermal import Session,decode,digest,read,sha,E,rm

BEFORE={0:('1000+470','820'),500:('1500+56','820+27'),1000:('1600+39','820+56')}
AFTER={0:('1200+240','820'),500:('1500+56','820+18'),1000:('1600+51','820+43')}


def plan():
    for pf in AFTER:
        for side in [0,1]:
            high=164.1 if side else 166.9
            rise=0 if side else 60
            kind='matched' if pf!=1000 else 'assembled'
            def task(label,pair,group=kind,low=.6,hz=20000,n=1200):
                a,b=pair
                req=f'{group}:{pf}:{a}:{b}:{high}:{low}:{side}:{hz}:{rise}:{n}'
                return label,req
            if pf==1000:yield task('first',('1600+39','820+43'))
            yield task('retained',BEFORE[pf],'prior')
            for hz,n in [(20000,1200),(20000,2400),(1000,1200),(20,1200)]:
                yield task('candidate',AFTER[pf],hz=hz,n=n)
            yield task('low_side',AFTER[pf],low=.5 if side else .7)


def verify(row,desc):
    q,c,x=[row[k] for k in ('request','calibration','result')]
    assert q['hz']==c['hz'] and q['edge']==c['edge'] and q['pf']==c['pF']
    assert c['allowance']==q['allowance'] and c['values']==q['parts']
    assert c['high_ohm']==q['high'] and c['low_ohm']==q['low']
    assert abs(c['initial_Vrms']-rm.TARGET)<.00005
    assert 110.6<c['trim_ohm']<.894*c['allowance']['pot']-110.6
    assert c['bridge_db']==(20.1 if q['edge'] else 19.9)
    for key in ('low','high'):
        w=x['winding'][key]
        assert abs(w['ohm']-q[key]*(1+.00393*q['rise']))<1.e-8
        assert abs(w['watt']-w['rms_A']**2*w['ohm'])<1.e-9
    assert abs(x['winding_W']-sum(r['watt'] for r in x['winding'].values()))<1.e-8
    assert x['step_s']<=1.00001/(q['hz']*q['steps'])
    original=rm.LIMITS[str(q['hz'])]
    assert len(original)==len(x['limits_V'])==2
    assert all(abs(a-b)<1.e-8 for a,b in zip(original,x['limits_V']))
    lo,hi=original
    m=min(x['peak_V']-lo,hi-x['peak_V'])
    assert abs(m-x['margin_V'])<1.e-8
    signs=(c['corner'].get('initial_signs') or [])
    assert len(signs) in (0,11)
    return dict(test=desc,ok=m>=0,cycle_fraction_of_distance=x['last_cycle_change_V']/max(1.e-10,abs(m)),**row)


def group(rows,complete):
    items={}
    for r in rows:
        q=r['request']
        items[r['test'],q['pf'],q['edge'],q['hz'],q['steps']]=r
    assert len(items)==len(rows)==len(set(r['key'] for r in rows))
    comparisons=[]
    for pf in AFTER:
        for side in [0,1]:
            a=items.get(('candidate',pf,side,20000,1200))
            b=items.get(('candidate',pf,side,20000,2400))
            if not (a and b):
                assert not complete
                continue
            assert a['calibration']==b['calibration'] and a['after']==b['after']
            x,y=a['result'],b['result']
            change=abs(x['peak_V']-y['peak_V'])
            assert change<.005 and abs(x['winding_W']-y['winding_W'])<.0002
            assert a['ok']==b['ok']
            comparisons.append(dict(pf=pf,edge=side,fine_peak_V=y['peak_V'],fine_distance_V=y['margin_V'],
                step_change_V=change,cycle_change_V=y['last_cycle_change_V'],fine_W=y['winding_W'],
                difference_W=abs(x['winding_W']-y['winding_W']),pass_voltage=b['ok']))
    final={}
    for desc in ('first','retained','candidate','low_side'):
        sel=[r for r in rows if r['test']==desc and not (desc=='candidate' and
            r['request']['hz']==20000 and r['request']['steps']==1200)]
        if not sel:continue
        final[desc]=dict(rows=len(sel),inside=sum(r['ok'] for r in sel),minimum_margin_V=min(r['result']['margin_V'] for r in sel),
               maximum_winding_W=max(r['result']['winding_W'] for r in sel),failed=[r['key'] for r in sel if not r['ok']])
    if complete:
        assert len(comparisons)==6 and len(rows)==38
        assert [final[k]['rows'] for k in ('first','retained','candidate','low_side')]==[2,6,18,6]
    return comparisons,final


def review(folder,stage):
    assert stage in ('first','all')
    engine=Session(folder)
    jobs=list(plan())
    assert len({k for _,k in jobs})==len(jobs)==38
    selected=jobs if stage=='all' else [(k,a) for k,a in jobs if k=='first' or
        (k=='candidate' and a.split(':')[7]=='20000' and (a.startswith('assembled:') or a.endswith(':1200')))]
    assert len(selected)==(38 if stage=='all' else 10)
    rows=[]
    for desc,item in selected:
        q=decode(item)
        row=engine.run(q,load_only=True)
        assert digest(row['request'])==digest(q)
        rows.append(verify(row,desc))
    pairs,stats=group(rows,stage=='all')
    out=dict(readings=engine.fb,inputs={**engine.inputs,Path(__file__).name:sha(Path(__file__))},
        hardware_verified=False,release=False,completed=stage=='all',sweep=stage,scope='Separate calibration per initial tolerance sample. Fixed wiper under drift. Correlated bounds selected by a linear prefilter. No overdrive, thermal or transformer release.',
        starting_temperature_assumed_C=20.,copper_alpha=.00393,rows=rows,step_comparisons=pairs,counts=stats)
    print('hot_review.py',stage,len(rows),len(pairs),[(k,v['inside'],v['rows'],v['minimum_margin_V']) for k,v in stats.items()])
    path=E/'hot-filter.json'
    if path.exists() and read(path).get('completed') and stage!='all':
        assert all(row in read(path)['rows'] for row in rows)
        return
    path.write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':review(Path(sys.argv[1]),sys.argv[2])
