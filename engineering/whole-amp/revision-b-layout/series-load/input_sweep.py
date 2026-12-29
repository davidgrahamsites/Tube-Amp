"""Run the rounded series-control load. Validate this adapter against all 464 earlier +35 mA cases."""
from installed_regulators import *
import installed_regulators as adapter
import balance_retry


def inputs(supply):
    files=[full.REFERENCE,prior.OUT,Path(prior.__file__),Path(full.__file__),Path(check.__file__),
           E/'demands.json',Path(adapter.__file__),Path(balance_retry.__file__),Path(__file__),Path(r.J.feeds.__file__),
           Path(r.J.feeds.base.__file__)]
    return {**supply.inputs,**{str(p.relative_to(R.parent)):sha(p) for p in files}}


def controls(supply,jobs):
    control=read(prior.OUT)
    assert control['increment_mA']==35 and control['cases']==464 and not control['release']
    assert all(control['inputs'][n]==v for n,v in supply.inputs.items())
    assert control['inputs'][Path(prior.__file__).name]==sha(Path(prior.__file__))
    for group in jobs:
        i=group[0]
        z=measure(supply,i,35,True)
        for j in group:
            old=control['rows'][j]
            assert old['index']==j and old['source_index']==i
            assert check.diff(dict(z,index=j,source_index=i),old)<1.e-9
    print('input_sweep.py 35 mA control matched',len(control['rows']),flush=True)
    return control


def summarize(data):
    valid=[row for row in data if row['valid_input']]
    totals=check.summary(data)
    totals.update(legacy_misses=[q['index'] for q in data if not q['old_feed']['checks']['headroom']],
        failures=[q['index'] for q in data if not q['valid_input']],
        regulated_count=len(valid),min_U4_V=min(q['U4_V'] for q in data),min_U5_V=min(q['U5_V']for q in data),
        min_U6_margin_V=min(q['headroom_V']['U6']for q in valid),
        max_U6_A=max(q['U6_out_A'] for q in data))
    totals['thermal']={}
    for option in limits.SINKS:
        by_temp=[(max(q['temperatures_C'][option].values()),q['index'])for q in valid]
        c,i=max(by_temp)
        totals['thermal'][option]=dict(above=[n for t,n in by_temp if t>limits.LIMIT],max_C=c,index=i)
    return totals


def run(folder,verify,only_controls):
    supply=Supply(folder)
    info=inputs(supply)
    request=demand()
    assert read(E/'demands.json')==request
    step=request['bounds_mA']['reference_off']
    assert step==39
    jobs=full.groups(supply)
    control=controls(supply,jobs)
    if only_controls:return
    # The low-line cases go first. Keep the other pilot cases at the end for cache reuse.
    jobs.sort(key=lambda g:(g[0] in check.POINTS and g[0] not in (60,61),control['rows'][g[0]]['positive_V'][0]))
    table={}
    retried=[]
    for n,group in enumerate(jobs,1):
        i=group[0]
        q,repeat=balance_retry.point(supply,i,step,verify)
        if repeat:retried.append(repeat)
        for j in group:
            old=control['rows'][j]
            assert i==old['source_index'] and j not in table
            assert old['reference_digest']==q['reference_digest']
            assert all(old[k]==q[k] for k in ('line_V','mode','tap'))
            table[j]=dict(q,index=j,source_index=i)
        if n<=8 or n%4==0 or n==len(jobs):
            print('input_sweep.py matched',len(table),'of 464',n,'of 336',i,q['positive_V'][0],q['valid_input'],flush=True)
    data=[table[i] for i in range(464)]
    assert len({v['digest']for v in data})==len(jobs)==336
    assert inputs(supply)==info
    record=dict(**HOLD,inputs=info,increment_mA=step,control_matches=len(control['rows']),
        rows=data,balance_retries=retried,cases=len(data),decks=len(jobs),totals=summarize(data),
        by_tap={str(t):summarize([q for q in data if q['tap']==t]) for t in (120,220)},
        method='Apply the rounded increase for the series control and disabled right channel to U6. Preserve the previous U4 check. Evaluate installed U4 and U5 independently. Keep each failed input. Heat values assume regulated steady operation.')
    path=E/'source-39.json'
    if verify:assert read(path)==record
    else:
        tmp=path.with_suffix('.new')
        tmp.write_text(json.dumps(record,separators=(',',':'),allow_nan=False)+'\n')
        tmp.replace(path)
    print('input_sweep.py',record['totals'])


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1])/'board','--check'in sys.argv,'--controls'in sys.argv)
