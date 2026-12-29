"""Validate the revised control table and apply its rounded upper load to 464 solved regulator cases."""
from local_rails import *
import local_rails as taps
DOC=R/'return-control/evidence/results.json'
VALUES=DOC.with_name('feed-control.csv')
OUT=E/'local-35.json'


def demand_cases():
    data=read(DOC)
    assert not any(data[k]for k in HOLD)
    now=installed.rows(VALUES)
    then=installed.rows(FEED)
    chain=installed.rows(CHAIN)
    assert now.keys()==chain.keys()==then.keys()
    credit=read(BASE)['available_A']*1000
    records=[]
    for x in data['load']['cases']:
        side='on'if x['right_on']else 'off'
        key=f"J2_{int(10*x['J2_V'])}_drop_{int(10*x['D1_V'])}_{side}_mA"
        values={k:float(v[key])for k,v in now.items()}
        peak=max(values.values())
        assert min(values.values())>0 and abs(peak-x['max_mA'])<1.e-8
        assert abs(peak-values[x['case']])<1.e-8
        old=max(float(q['reference_'+key])for q in chain.values())
        limits.require(old,x['previous_mA'])
        for n,count in x['above'].items():assert count==sum(v-credit>float(n) for v in values.values())
        limits.require(peak-credit,x['addition_mA'])
        records.append(dict(column=key,rows=len(values),max_mA=peak,peak=x['case'],right=side,
            series_mA=old,extra_mA=peak-credit,short_mA=x['V3_short_add_mA']))
    assert len(set(x['column']for x in records))==len(records)==12
    groups={side:max(x['extra_mA']for x in records if x['right']==side)for side in ('off','on')}
    high=max(x['short_mA']for x in records if x['right']=='off')
    assert math.ceil(groups['off'])==35 and math.ceil(high)==37 and math.ceil(groups['on'])==47
    return dict(groups=records,old_allocation_mA=credit,high_mA=groups,high_short_mA=high,
        extra_room_uA=(35-groups['off'])*1000)


def evaluate(path,s):
    spec=read(path)
    p=read(PATHS)
    assert all(sha(R.parent/k)==v for k,v in p['inputs'].items())
    assert all(spec['inputs'][k]==v for k,v in s.inputs.items())
    with np.load(RAW,allow_pickle=False)as t:foil=t['enable'][:,4:]
    joints=probes()
    rr={name:x['results']['reduced']['mohm']/1000 for name,x in p['series'].items()}
    assert spec['cases']==len(spec['rows'])==464 and spec['increment_mA']==35
    assert len({c['digest']for c in spec['rows']})==336 and not spec['totals']['failed_input']
    out=[calculate(c,s.currents['rows'][i],p,foil,rr,joints)for i,c in enumerate(spec['rows'])]
    first,=[q for q in read(OUTPUT)['rows']if q['extra_mA']==35]
    assert check.diff(first,out[61])<1.e-10
    assert all(q['source_valid']for q in out)
    return out


def run_all(root,verify):
    proposal=demand_cases()
    supply=Supply(root/'board')
    table=evaluate(prior.OUT,supply)
    limits_at={}
    for name in ('+15V','-15V'):
        v=[r['audio'][name]for r in table]
        limits_at[name]=dict(max_A=max(q['current_A']for q in v),above=sum(q['above_probe']for q in v),
            min_limit_mohm=min(q['limit_first_mohm']for q in v),
            worst_V={label:max(q[label]['drop_V'] for q in v) for label in ('normal','joint')})
    records=dict(cases=len(table),source_min_V=min(q['reference_V']for q in table),
        u6_min_V=min(q['raw']['trace_only_V']for q in table),
        positive_load_A=max(q['raw']['regulator_A']for q in table),
        positive_over=sum(q['raw']['legacy_probe_exceeded']for q in table),audio=limits_at)
    files=[prior.OUT,DOC,VALUES,BASE,CHAIN,FEED,Path(__file__),Path(taps.__file__),OUTPUT,PATHS,RAW]
    data=dict(inputs={str(k.relative_to(R.parent)):sha(k)for k in files},proposal=proposal,rows=table,
        summary=records,method='Use the single 35 mA load with the right channel off. The static control branch short estimate exceeds 35 mA. Do not extend the result to that condition or to the second channel.',**HOLD)
    if verify:assert check.diff(read(OUT),data)<1.e-10
    else:OUT.write_text(json.dumps(data,allow_nan=False,separators=(',',':'),sort_keys=True)+'\n')
    print('held_feed.py',proposal['high_mA'],records)


if __name__=='__main__':
    assert __debug__
    run_all(Path(sys.argv[1]),'--check'in sys.argv)
