"""Recalculate archived case decisions. Replay the signal tools without overwriting their evidence."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from math import sqrt
import json
import re
import sys
import subprocess

from native_checks import WHOLE,OUT

SIM=WHOLE/'simulation'
SIGNAL=SIM/'signal-checks'
SOURCE=['channel-loop-envelope','hot-feedback-envelope','mable-parallel-rated-speaker','mable-parallel-108-rating']


def inputs(name):
    return json.loads((SIM/(name+'.json')).read_text())


def feedback(rows,tag):
    by_load={}
    all_rows=[]
    for row in rows:
        passed=0
        for tap,cap,presence,load,gm,angle,peak,hz in row[tag]['cases']:
            failures=[]
            if gm is not None and gm<10:
                failures.append('gain')
            if angle is not None and angle<45:
                failures.append('angle')
            if peak>3:
                failures.append('peak')
            case=dict(mains_V=row['mains_V'],tap_ohm=tap,winding_pF=cap,presence=presence,load=load,
                      gm_dB=gm,angle_deg=angle,peak_dB=peak,peak_Hz=hz,failures=failures)
            passed+=not failures
            all_rows.append(case)
            by_load.setdefault(load,[]).append(case)
        assert passed==row[tag]['overall']['pass_all']
    def stats(items):
        result=dict(count=len(items),passed=sum(not r['failures'] for r in items),
                    failed_gain=sum('gain' in r['failures'] for r in items),
                    failed_angle=sum('angle' in r['failures'] for r in items),
                    failed_peak=sum('peak' in r['failures'] for r in items),
                    failed_peak_only=sum(r['failures']==['peak'] for r in items),
                    no_gain_crossing_metric=sum(r['gm_dB'] is None for r in items),
                    no_unity_metric=sum(r['angle_deg'] is None for r in items))
        for metric,worst in [('gm_dB',min),('angle_deg',min),('peak_dB',max)]:
            result[metric]=worst((r for r in items if r[metric] is not None),key=lambda r:r[metric],default=None)
        return result
    return dict(all=stats(all_rows),by_load={name:stats(items) for name,items in by_load.items()},
                by_tap={str(t):stats([r for r in all_rows if r['tap_ohm']==t]) for t in (4,8,16)})


def rated(saved):
    runs=saved['runs'][-2:]
    assert [r['steps_per_cycle'] for r in runs]==[128,256]
    assert runs[0]['input_mVpk']==runs[1]['input_mVpk']
    coarse,fine=(r['last_four_100ms'][-1] for r in runs)
    prev=runs[1]['last_four_100ms'][-2]
    p=fine['power_W']
    components=[abs(25-p),abs(p-coarse['power_W']),abs(p-prev['power_W'])]
    assert abs(sum(components)-next(saved['decision'][k] for k in ('observed_error_and_drift_sum_W','sum_observed_power_errors_W') if k in saved['decision']))<1e-10
    cases=[s for r in runs for s in r['steady_winding_sensor']['phase_cases']]
    sensor={}
    for kind in ('slow','fast'):
        limit=runs[-1]['steady_winding_sensor'][kind+'_limit_A']
        high=max(next(v for k,v in row.items() if k.startswith(kind+'_')) for row in cases)
        sensor[kind]=dict(limit_A=limit,observed_max_A=high,headroom_mA=1000*(limit-high))
    d=fine['distortion_pct']
    assert abs(d-saved['decision']['THD_H2_to_H10_pct'])<1e-9
    assert abs(fine['total_AC_W']-p*(1+(d/100)**2))<.005
    bank=fine['bank_and_pass']
    return dict(checkpoint=saved['checkpoint'],drive_mVpk=runs[-1]['input_mVpk'],fundamental_W=p,
                total_AC_W=fine['total_AC_W'],power_errors_W=components,error_sum_W=sum(components),
                room_to_limit_W=.025-sum(components),H2_H10_pct=d,margin_to_5_percentage_points=5-d,
                coarse_H2_H10_pct=coarse['distortion_pct'],winding=sensor,phase_snapshots=len(cases),
                B_MAIN_V=bank['b_main'],rectifier_A=bank['cb506_rect'],one_ideal_cap_A=bank['equal_56uF_each_A'])


def front(saved):
    result={}
    for ch in ('clean','dirty'):
        rows=[r for r in saved['front'] if r['channel']==ch and r['route']=='normal' and r['volume']==1]
        at=lambda row,hz:next(r for r in row['points'] if r['hz']==hz)
        typical,=[r for r in rows if not r['control_fractions']]
        peak=max(rows,key=lambda r:at(r,1000)['external_send_V_per_V'])
        result[ch]=dict(samples=len(rows),default_small_signal=typical['points'],
                   max_1k_sample_gain_V_per_V=at(peak,1000)['external_send_V_per_V'],
                   settings_at_sample=peak['control_fractions'])
    return dict(conditions=saved['conditions'],cases=len(saved['front']),receiver_runs=len(saved['receiver']),
                channel=result,limit='Each front-end number is a linearized gain. It is not a clipping or maximum drive rating.')


def replay():
    sys.path.insert(0,str(SIGNAL/'tools'))
    import run_checks
    t=subprocess.run([sys.executable,'-B','-m','unittest','test_signals.py'],cwd=SIGNAL/'tools',
                     capture_output=True,text=True,check=True)
    count=int(re.search(r'Ran (\d+) tests',t.stderr)[1])
    original=SIGNAL/'results/summary.json'
    with TemporaryDirectory(prefix='renegade-waveform-check-') as dest:
        run_checks.DEST=Path(dest)
        run_checks.run()
        data=json.loads((Path(dest)/'summary.json').read_text())
        ref=json.loads(original.read_text())
        assert all(data[k]==v for k,v in ref.items() if k not in ('python','numpy','command'))
    return dict(tests=count,replays=data['passed'],reference_sha256=sha256(original.read_bytes()).hexdigest(),
                exact_summary_match=data==ref,alias_test=data['alias']['cases'][:2],
                clipped_trace_equal_weight_pct=data['archive'][2]['equal_weight_error_pct'],
                wet_length=[data['wet'][k] for k in ('input_samples','impulse_samples','output_samples')])


def main():
    hot=inputs(SOURCE[1])
    result=dict(source_sha256={n+'.json':sha256((SIM/(n+'.json')).read_bytes()).hexdigest() for n in SOURCE},
                front=front(inputs(SOURCE[0])),rated=[rated(inputs(n)) for n in SOURCE[2:]],
                scope=hot['scope'],feedback={k:feedback(hot['rows'],k) for k in ('native','trial')},
                rated_taps={str(r):dict(Vrms=sqrt(25*r),Arms=sqrt(25/r),primary_ohm_if_8ohm=6600*8/r) for r in (4,8,16)},
                signals=replay(),hardware_verified=False,
                limits='Recount from the saved CB-363, CB-370, CB-506 and CB-507 cases plus an independent replay of the signal checks. Distinct model generations. A missing crossing retains the historical screen convention. It gives no measured margin.')
    (OUT/'amplifier.json').write_text(json.dumps(result,indent=2,allow_nan=False,ensure_ascii=False)+'\n')
    for key,s in result['feedback'].items():
        print(key,{k:v for k,v in s['all'].items() if isinstance(v,int)})
        print('by load',[(k,v['passed'],v['count']) for k,v in s['by_load'].items()])
    for record in result['rated']:
        print(record['checkpoint'],record['winding'])


if __name__=='__main__':
    main()
