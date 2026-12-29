"""Reservoir loss of input. Keep hold time, interruption current, and off-state leakage separate."""
from itertools import product
from math import isclose
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
R=HERE.parents[1]/'revision-b'
E=R/'return-control/evidence'
OUT=HERE/'evidence/reserve.json'
def read(p):return json.loads(p.read_bytes())


def window(v,load,limit,cap,retention,delay=0):
    samples=((100,limit),(300,10.),(600,4.5))
    required=[load*(t+delay)/(v-floor)for t,floor in samples]
    actual=[v-load*(t+delay)/(cap*retention)for t,_ in samples]
    margin=[val-floor for val,(_,floor) in zip(actual,samples,strict=True)]
    return dict(start_V=v,current_A=load,nominal_uF=cap,fraction=retention,extra_us=delay,
        required_uF=required,present_uF=cap*retention,after_V=actual,margin_V=margin,
        passed=min(margin)>=0,extra_delay_limit_us=min((v-floor)*cap*retention/load-t for t,floor in samples),
        current_limit_A=min((v-floor)*cap*retention/(t+delay) for t,floor in samples))


def ledger():
    prior=read(E/'results.json')
    fault=read(E/'fault.json')['variants']['two']['power']
    base=read(R/'return-safing/evidence/limits.json')['power']
    # Count the sensor overdrive and current step once. The low detector face controls.
    vp=base['VP']
    onset=vp['fall_V'][0]-vp['overdrive_V']-base['bridge']['voltage_step_V']
    assert isclose(onset,base['bridge']['start_V'])
    target=prior['new']['supply_min_V']
    extra=prior['new']['led_A']+base['bridge']['reverse_allowance_A']
    cases=[window(v,a+extra,target,c,.6,t) for v,a,c,t in product(
        (onset,14.1),(1,2,3),(200,300,660,880,940,990,1040,1100,1320),(0,5,10,20))]
    old=prior['VP']
    for orig in old:
        found,=[q for q in cases if q['start_V']==orig['start_V']and q['current_A']==orig['total_A']
          and q['present_uF']==orig['C_uF']and q['extra_us']==0]
        assert all(isclose(found['after_V'][i],orig[f'at_{t}us_V'])for i,t in enumerate((100,300,600)))
    # Remove the three old leakage terms before adding a replacement bank and reverse path.
    c=prior['control']
    before=c['stopped_VP_prior_uA']
    assert (before['C21_C24_uA'],before['D1_uA'])==(100,500)
    fixed=fault['VP_stopped_new_uA']-before['C21_C24_uA']-before['D1_uA']-50
    residual=[]
    for u,reverse in product((150.,220.,235.,247.5,275.,285.,330.,742.5), (322.,400.,500.)):
        residual.append(dict(bank_uA=u,reverse_uA=reverse,stopped_uA=fixed+u+reverse,
            reserve_uA=3000-fixed-u-reverse,passed=fixed+u+reverse<=3000))
    select=[q for q in cases if q['start_V']==onset and q['current_A']==3+extra and q['extra_us']==0]
    assert select[1]['passed']==False and select[5]['passed']
    return dict(hold=True,release=False,hardware_verified=False,operation_authorized=False,order=False,
        windows_us=[100,300,600],threshold_V=[target,10.,4.5],start_V=onset,extra_A=extra,
        replayed=len(old),fixed_stopped_uA=fixed,leakage=residual,cases=cases,low_three_A=select)


if __name__=='__main__':
    assert __debug__
    d=ledger()
    if '--check'in sys.argv:assert read(OUT)==d
    else:OUT.write_text(json.dumps(d,allow_nan=False,separators=(',',':'))+'\n')
    print('reserve.py',len(d['cases']),sum(c['passed']for c in d['cases']),'cleared.',
          len(d['leakage']),sum(c['passed']for c in d['leakage']),'leakage checks cleared.')
    print('reserve.py 3 A',[(r['nominal_uF'],round(min(r['margin_V']),5))for r in d['low_three_A']])
