"""Recompute the voltage intervals. Compare both boundaries in each saved transient."""
from hashlib import sha256
from pathlib import Path
from math import isfinite, isclose
import sys
import json
import loose_match as trial
from loose_match import ac,E


def ratios(rows):
    bands=[]
    for r in rows:
        a,b=r['points']['20000']['normalized_grid']
        assert 1<a<b
        bands.append((a,b,r['index']))
    bands.sort()
    edges=[]
    for (_,a,i),(b,_,j) in zip(bands,bands[1:]):
        assert a<b
        q=(b/a)**.25
        limit=(q-1.)/(q+1.)
        def separate(e):
            return b-a*((1.+e)/(1.-e))**4
        assert 0<limit<1 and abs(separate(limit))<1.e-12
        assert separate(.999*limit)>0>separate(1.001*limit)
        edges.append(dict(first=i,second=j,one_max=a,two_min=b,per_reading=limit))
    return min(edges,key=lambda r:r['per_reading'])


def verify_case(row,reference,goal):
    extra=row['high_pF']
    origin=trial.match(extra,goal)
    assert all(row[k]==v for k,v in origin.items())
    assert abs(row['points']['1000']['gain']-goal)<1.e-10
    assert len(row['cases'])==4
    columns=[]
    for i,r in enumerate(row['cases']):
        old=reference[i]
        assert r['direction']==old['direction'] and r['corner']==old['corner']
        assert r['bridge_db']==old['bridge_db'] and r['RF_ohm']==old['RF_ohm']
        assert r['hz']==20000 and r['plan']=='tight'
        assert abs(r['fitted_Vrms']-trial.rm.TARGET)<5.e-5
        if extra:
            assert r['inputs']=={'Lleak':row['leak_H'],**old['inputs']}
            assert r['after_hash']!=old['after_hash']
        else:assert old==r
        v=r['result']
        assert v['solver']=='default' and v['steps']==(1200,2400)[i%2]
        assert v['raw_points']>17*v['steps'] and 0<v['last_max_step_s']<=1.0001/(20000*v['steps'])
        lo,hi=v['window_Vpk']
        assert v['window_Vpk']==old['result']['window_Vpk']
        y=v['JR1']['fundamental_Vpk']
        delta=[y-lo,hi-y]
        assert isfinite(y) and y>0 and abs(min(delta)-v['signed_margin_V'])<1.e-8
        shift=v['JR1']['last_cycle_change_V']
        if i%2:
            coarse=row['cases'][i-1]
            assert (r['start_hash'],r['after_hash'])==(coarse['start_hash'],coarse['after_hash'])
            step=abs(y-coarse['result']['JR1']['fundamental_Vpk'])
            assert step<.01
            columns.append(dict(direction=r['direction'],leg_ohm=r['leg_ohm'],peak_V=y,lower_V=delta[0],
                upper_V=delta[1],inside=lo<=y<=hi,last_cycle_change_V=shift,step_delta_V=step,
                least_margin_V=min(delta),nearest=('lower','upper')[int(delta[1]<delta[0])]))
    return dict(high_pF=extra,leak_uH=row['leak_H']*1.e6,columns=columns,
        model_gain=row['points']['1000']['gain'],model_gain_20k=row['points']['20000']['gain'],
        min_V=min(r['least_margin_V'] for r in columns))


def study():
    paths=[E/(k+'.json') for k in ('loose-match','trim-centered','loose-options')]
    matched,base,options=[json.loads(p.read_text()) for p in paths]
    assert not any(d['hardware_verified'] or d['release'] for d in (matched,base,options))
    assert options==ac.collect()
    assert matched['goal_VV']==options['rows'][0]['points']['1000']['indicated_VV']
    assert [r['high_pF'] for r in matched['rows']]==[0,500,1000]
    refs=sorted([r for r in base['rows'] if r['hz']==20000 and r['plan']=='tight'],
        key=lambda v:(v['bridge_db'],v['result']['steps']))
    assert len(refs)==4
    results=[verify_case(q,refs,matched['goal_VV']) for q in matched['rows']]
    # Independent linear scaling test only. It does not replace a new transient solve.
    lo,hi=refs[0]['result']['window_Vpk']
    def needed(items):
        y=[k['peak_V'] for v in items for k in v['columns']]
        return [lo/min(y),hi/max(y)]
    for r in results:r['scale']=needed([r])
    common=needed(results)
    assert common[0]>common[1]
    verified=0
    for file in [E/f'fixed-trim-{i}.json' for i in ac.CASES]+[E/'trim-centered.json']:
        if file not in paths:paths.append(file)
        for entry in json.loads(file.read_text())['rows']:
            data=entry['result']
            a,b=data['window_Vpk']
            x=data['JR1']['fundamental_Vpk']
            assert abs(min(x-a,b-x)-data['signed_margin_V'])<1.e-7
            verified+=1
    assert verified==78
    paths.extend([Path(__file__),Path(trial.__file__),Path(ac.__file__)])
    for p in paths:
        if p.name in matched['hashes']:assert sha256(p.read_bytes()).hexdigest()==matched['hashes'][p.name]
    return dict(release=False,hardware_verified=False,automatic_selection=False,rows=results,
        earlier_checked=verified,common_scale=common,closest=ratios(options['rows']),hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
        samples=sum(x['result']['raw_points'] for q in matched['rows'] for x in q['cases']),
        scope='Compute the nearest limit from both margins. The names low and high describe the applied component errors. They do not determine the nearer voltage limit. Preserve cycle-to-cycle drift and integration step change separately.')


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--write'],['--check'])
    result=study()
    f=E/'loose-limits.json'
    raw=json.dumps(result,allow_nan=False,indent=1)+'\n'
    if sys.argv[1]=='--write':f.write_text(raw)
    assert f.read_text()==raw
    print(result['samples'],result['closest'])
    for r in result['rows']:print(r['high_pF'],r['min_V'])
