"""Carry a two-stage shutdown control through the first low-line supply miss. Keep both channels separate."""
from installed_regulators import *
import installed_regulators as supply_reader
STUDY=R/'return-control/evidence'
FAULT=STUDY/'fault.json'
FEEDS=[STUDY/f'feed-{name}.csv' for name in ('one','two','three')]
HERE_OUT=E/'fault-input.json'


def maximum():
    reference=read(FAULT)
    assert reference['hold'] and not reference['hardware_verified']
    assert not reference['operation_authorized'] and not reference['order']
    baseline=rows(STUDY/'feed-control.csv')
    assert reference['baseline_sha256']['feed-control.csv']==sha(STUDY/'feed-control.csv')
    assert baseline.keys()==rows(FEED).keys()
    budget=1000*read(BASE)['available_A']
    groups=[]
    for file in FEEDS:
        data=rows(file)
        assert data.keys()==baseline.keys() and len(data)==576
        for side in ('off','on'):
            peaks=[]
            for volts in (145,150,154):
                for drop in (0,9):
                    name=f'J2_{volts}_drop_{drop}_{side}_mA'
                    peak,row=max((float(v[name]),k)for k,v in data.items())
                    assert all(0<float(baseline[k][name])<=float(r[name]) for k,r in data.items())
                    peaks.append((peak,row,name))
            value,which,column=max(peaks)
            groups.append(dict(source=file.name,right=side,maximum_mA=value,column=column,row=which,
                    extra_mA=value-budget,round_mA=math.ceil(value-budget)))
    size=[q['round_mA']for q in groups if q['source']=='feed-two.csv']
    assert size==[36,47]
    ceiling=max(x['V3_short_add_mA']for x in read(STUDY/'results.json')['load']['cases']if not x['right_on'])
    assert math.ceil(ceiling)==37
    return dict(allowance_mA=budget,hard_limit_mA=ceiling,comparison=groups,demands=[size[0],math.ceil(ceiling),size[1]])


def run(source,verify):
    demand=maximum()
    supply=Supply(source/'board')
    old=read(E/'boundary.json')
    assert all(old['inputs'][k]==v for k,v in supply.inputs.items())
    initial=old['cases']
    results=[]
    for ma in demand['demands']:
        q=measure(supply,61,ma,verify)
        assert q['increment_mA']==ma and q['line_V']==198 and q['path']=='loaded wiring'
        assert q['U4_V']>13 and q['U5_V']>8
        results.append(q)
        print('fault_input.py',ma,q['positive_V'][0],q['U4_V'],q['valid_input'],flush=True)
    merged=sorted(initial+results,key=lambda x:x['increment_mA'])
    assert len(merged)==11 and len({q['digest']for q in merged})==11
    assert all(a['positive_reserve_V']>b['positive_reserve_V']for a,b in zip(merged,merged[1:]))
    assert [q['valid_input']for q in results]==[True,True,False]
    refs=[Path(__file__),FAULT,BASE,E/'boundary.json',Path(supply_reader.__file__),
            STUDY/'feed-control.csv',STUDY/'results.json',FEED,*FEEDS]
    value=dict(inputs={**supply.inputs,**{str(f.relative_to(R.parent)):sha(f) for f in refs}},**HOLD,
              cases=results,loads=demand,method='Use the highest static load for each control. Subtract the existing J2 current once. Round the two-stage demand and branch ceiling up before solving. Preserve the four prior 16 V misses.')
    if verify:assert read(HERE_OUT)==value
    else:HERE_OUT.write_text(json.dumps(value,allow_nan=False,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),'--check'in sys.argv)
