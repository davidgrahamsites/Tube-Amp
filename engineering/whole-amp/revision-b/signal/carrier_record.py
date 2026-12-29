"""Bind trial T05 power to the U6 allowance without updating the production power budget."""
from pathlib import Path
import sys
import json
import carrier_jobs as jobs
import bridge_budget as budget
from bin_snapshot import E,sha,read,identity

TEST='1000-0.7-0-20000-1200'
PILOT=E/'carrier-load.json'


def load_case(record):
    c=record['cycles']
    assert len(c)==2 and [x['cycle']for x in c]==[17,18]
    for y in c:
        assert 0<y['filter_A']<y['filter_peak_A']
        assert abs(y['common_W']+y['differential_W']-y['output_W'])<1.e-9
        balance=sum(y['losses_W'].values())+y['receiving_port_W']+sum(y['stored_W'].values())+y['error_W']
        assert abs(balance-y['output_W'])<1.e-10 and abs(y['error_W'])<1.e-5
    return dict(name=record['case'],filter_A=max(y['filter_A']for y in c),demand_W=max(y['output_W']for y in c),
             cycle_change_W=abs(c[0]['output_W']-c[1]['output_W']),margin_V=record['margin_V'],
             rms_leg_A=max(max(y['rms_A'][k]for k in ('positive','negative'))for y in c),
             rms_low_A=max(y['rms_A']['low']for y in c),rms_high_A=max(y['rms_A']['high']for y in c),
             peak_A=max(y['peak_A']for y in c),error_W=max(abs(y['error_W'])for y in c))


def budget_cases(cases):
    aux=read(E/'aux-limits.json')
    prior=read(E/'bridge-budget.json')
    alloc=prior['available_A']
    assert {p['extra_U6_A']for p in aux['profiles'].values()}=={alloc}
    assert prior['hashes'][budget.TABLE.name]==sha(budget.TABLE)
    scenarios=budget.evaluate(read(budget.TABLE),cases,alloc)
    for a in scenarios:
        a['additional_A']=a['peak']['A']-alloc
        assert abs(a['additional_A']*a['rail_V']+a['peak']['left_W'])<1.e-12
    inputs={p.name:sha(p) for p in (budget.TABLE,E/'aux-limits.json',E/'bridge-budget.json',
                    Path(budget.__file__),Path(__file__))}
    return dict(hardware_verified=False,release=False,available_A=alloc,scenarios=scenarios,inputs=inputs,
        method='Use maximum cycle means from cycles 17 and 18. The 15 V average bridge waveform stays fixed in the voltage sensitivity. Add the separate analog, protection and modeled filter loads once. This calculation omits switching ripple, magnetic losses, startup and hardware variation.')


def pilot(root):
    case,=[x for x in jobs.snap.jobs(root,['screen']) if identity(x)==TEST]
    meter=jobs.Cache(root)
    record=meter.query(case,'reference',True)
    assert record['deck']==case['result']['transient_hash']
    load=load_case(record)
    account=budget_cases([load])
    assert all(x['over']==1 for x in account['scenarios'])
    return dict(**account,sample_count=1,request=case['request'],meter=meter.inputs,load=load,record=record)


def save(file,result,verify):
    if verify:assert read(file)==result,file
    else:file.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print(file.name,result['sample_count'],result['available_A'],max(a['additional_A'] for a in result['scenarios']))


if __name__=='__main__':save(PILOT,pilot(Path(sys.argv[1])),'--check'in sys.argv)
