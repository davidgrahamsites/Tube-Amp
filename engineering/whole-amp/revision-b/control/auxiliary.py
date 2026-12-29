"""Exercise both auxiliary banks with the revised logic load and direct capture of regulator losses."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

REV=Path(__file__).resolve().parents[1]
AUX=REV.parent/'aux-supply'
sys.path.insert(0,str(AUX/'tools'))
import check_return_protection_margin as feed
from check_return_mode_feed import trial_manifest
from check_control_feed_resistance import read,wire_resistance
import trench_bridge_feed as bridge
from split_regulator_sinks import evaluate
import screen_envelope

REF=read('return-wire-feed.json')['rows']
EMPTY=read('return-raw-clock.json')['rows']['empty']
LOW,HIGH=read('control-feed-wirewound.json')['cases']['screened']['installed_pair_ohm']
OPTIONS={'earlier':(1.65,2.9,.50),'target':(1.0,2.0,.50),'coupled':(1.0,2.0,.80),'restricted':(2.0,3.5,.50)}


def junctions(power,option):
    a,b,c=OPTIONS[option]
    t=evaluate(power,70,a,b,1,c)
    for k in ('U4','U7'):
        t[k]-=.25*power[k]
    return t


def solve(index,empty,voltage=None,increment=.008,method=None):
    prior=(EMPTY if empty else REF)[index]
    (route,job,source,wiring,unloaded),integration=trial_manifest()[3]['mode_load'][index]
    v=prior['mains_V'] if voltage is None else voltage
    selector=120 if v<150 else 220
    mode=next(j[0][1][1] for j in trial_manifest()[3]['mode_load'] if j[0][1][1]['selector_V']==selector)
    job=(dict(job[0],mains_V=v),mode,*job[2:])
    # The high-line expansion uses an upper bound on both empty charger currents.
    raw=.01220 if not empty else (
        prior['held_charger_raw_A']+prior['timer_raw_A'] if voltage is None else .034+27/(5100*.99))
    case=((route,job,source,wiring,unloaded),integration)
    capture=[]
    original=bridge.test_case
    def save(*args,**kwargs):
        result=original(*args,**kwargs)
        capture.extend(result['feed_inputs'])
        return result
    failures=[]
    normal=screen_envelope.spice.load
    for precision in range(3):
        def adjust(d):
            tight='reltol=1e-9 abstol=1e-13 vntol=1e-10'
            assert d.count(tight)==1
            return normal(d.replace(tight,('reltol=1e-7 abstol=1e-11 vntol=1e-8',
                                        'reltol=1e-8 abstol=1e-12 vntol=1e-9',tight)[precision]))
        try:
            capture.clear()
            with patch.object(screen_envelope.spice,'load',adjust),patch.object(bridge,'test_case',save):
                row=feed.revised(case,prior['audio_A'],.120,method or prior['integration'],
                                 held_A=.00015+increment,raw_positive_A=raw)
            break
        except AssertionError as exc:
            if 'timestep too small' not in str(exc).lower():
                raise
            failures.append(precision)
    else:
        raise RuntimeError(('no transient',index,empty,voltage))
    assert abs(row['mains_V']-v)<1e-6 and len(capture)==2,(v,row['mains_V'],len(capture))
    if increment==0 and voltage is None:
        assert abs(row['U4_min_V']-prior['U4_min_V'])<1e-5
        assert all(abs(t-prior['junction_C'][k])<1e-5 for k,t in row['junction_C'].items())
    def temps(corner):
        cur=corner['U4_input_A']
        p=corner['base_watts'].copy()
        p['U4']+=cur**2*(7.2*(1-corner['tolerance'])-LOW)
        return dict(input_A=cur,watts=p,heat={opt:junctions(p,opt) for opt in OPTIONS})
    details=list(map(temps,capture))
    amp=max(c['input_A'] for c in details)
    series=wiring.get('series_ohm',.24)
    vin=row['positive_range_V'][0]-amp*(HIGH+wire_resistance()+series)-series*wiring.get('iq_A',.0034)
    conditions={k:ok for k,ok in row['checks'].items() if k not in ('regulator_temperature','control_headroom')}
    conditions['headroom']=vin>=13 and row['U5_min_V']>=8
    heat={opt:{d:max(c['heat'][opt][d] for c in details) for d in ('U4','U5','U6','U7')} for opt in OPTIONS}
    return dict(case=index,empty=empty,line_V=v,tap=job[1]['selector_V'],path=route,
       added_A=increment,raw_A=raw,old=voltage is None and increment==0,precision_retries=failures,
       method=row['integration'],digest=row['deck_sha256'],rms_A=row['winding_rms_A'],
       pos_V=row['positive_range_V'],neg_magnitude_V=row['negative_range_V'],
       U4_input_V=vin,U5_input_V=row['U5_min_V'],max_feed_A=amp,one_resistor_W=amp**2*HIGH/2,
       KCL_A=row['KCL_residual_A'],heat=heat,watts=[c['watts'] for c in details],checks=conditions,
       within={opt:all(conditions.values()) and max(h.values())<=97 for opt,h in heat.items()})


def jobs():
    for idx in (0,30,68):
        yield idx,True,None,0,None
    for idx in (0,30,68):
        yield idx,False,None,0,None
    for i in range(72):
        for charge in (False,True):
            yield i,charge,None,.008,None
    # Extra line views. Preserve the upper and lower loading choices for both tap settings.
    for line in (108.,120.,220.,235.4,242.):
        for i in (0,16,28,32,36,52,64,68):
            for charge in (False,True):
                for curve in (0,1,2,3):
                    idx=i+curve
                    yield idx,charge,line,.008,None


def task(item):
    i,params,folder=item
    key=sha256((str(params)+sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    target=folder/f'aux-{i:03}.json'
    if target.exists():
        data=json.loads(target.read_text())
        if data['key']==key:
            return data['result']
    print(i,params,flush=True)
    result=solve(*params)
    target.write_text(json.dumps(dict(key=key,result=result),allow_nan=False))
    return result


def main(folder,limit):
    runs=list(jobs())[:limit]
    with ProcessPoolExecutor(2) as pool:
        results=list(pool.map(task,[(i,r,folder) for i,r in enumerate(runs)]))
    compared=[r for r in results if not r['old']]
    if not compared:
        print('Reference',len(results))
        return
    counts={k:sum(r['within'][k] for r in compared) for k in OPTIONS}
    print(len(compared),counts,min(r['U4_input_V'] for r in compared),max(max(r['heat']['target'].values()) for r in compared))
    if not limit:
        data=dict(hardware_verified=False,added_A=.008,r4_pair_ohm=[LOW,HIGH],r5_ohm=18.2,
            method='Retain the two raw branches and 59.6 mA excitation budget for U6. Add 8 mA to the 5 V path. Rebuild 144 steady conditions. Check four loading patterns on each extra mains setting. Stored 70 C air, 0.75 K/W U4 and U7 contacts, 1 K/W U5 and U6 contacts.',
            scope='The extra lines use the 27 V charger ceiling. Test dedicated and shared sink resistance and cross heating. No installed airflow, transient heat, regulator model or fault interruption claim.',
            sink_K_W=OPTIONS,passes=counts,rows=results)
        (REV/'evidence/auxiliary.json').write_text(json.dumps(data,allow_nan=False,indent=2)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else None)
