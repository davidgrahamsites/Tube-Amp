"""Replay the CB-134 extra audio load and compare internal regulator cooling."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import json

from veto_supply_load import CURVES, replay
from split_regulator_sinks import MODULE, JC, evaluate

RESULTS = MODULE / 'results'
ADDED_PER_RAIL_A = .020

def compare(case, *, u5_feed_ohm=19.1):
    """Refer all three candidate sink bodies to the same 70 C inlet."""
    for row in case['rows']:
        tol = row['tolerance']
        i4 = row['U4_input_A']
        i5 = (11.4-row['U5_input_min_V'])/(20*(1+tol))
        w = row['watts'].copy()
        w['U4'] += .1*(1-tol)*i4**2
        w['U5'] += (20-u5_feed_ohm)*(1-tol)*i5**2
        junction = evaluate(w,70,2.25,4.15,1,.5)
        for dev in ('U4','U7'):
            junction[dev] -= .25*w[dev]
        row['present'] = dict(U4_input_min_V=case['positive_V']['min']-7.4*(1+tol)*i4,
                              U5_input_min_V=11.4-u5_feed_ohm*(1+tol)*i5, junction_C=junction, watts=w)
        p = w.copy()
        p['U4'] += .2*(1-tol)*i4**2
        shared = p['U6']+p['U7']
        sink = {'U4':70+2.25*p['U4']+.1*p['U5']+.5*shared,
                'U5':70+20*p['U5']+.1*p['U4']+.5*shared}
        for dev in ('U6','U7'):
            sink[dev] = 70+4.15*shared+.5*(p['U4']+p['U5'])
        temp = {dev:sink[dev]+(JC[dev]+(.75 if dev in ('U4','U7') else 1))*p[dev] for dev in p}
        row['separate_U5_trial'] = dict(U4_input_min_V=case['positive_V']['min']-7.2*(1+tol)*i4,
                                         U5_input_min_V=row['present']['U5_input_min_V'],junction_C=temp)
    return case

def summary(cases, name):
    rows = [r[name] for c in cases for r in c['rows']]
    return dict(U4_input_min_V=min(r['U4_input_min_V'] for r in rows),
                U5_input_min_V=min(r['U5_input_min_V'] for r in rows),
                hottest_junction_C={d:max(r['junction_C'][d] for r in rows) for d in JC})

def rectifier_jobs():
    cases = json.loads((RESULTS/'rail-power-budget.json').read_text())['refined']
    transformer = json.loads((RESULTS/'guard-transformer.json').read_text())
    base = transformer['baseline']
    veto = json.loads((RESULTS/'reservoir-bleed-supply.json').read_text())
    jobs = []
    for case,curve in product(cases,CURVES):
        mode = next(m for m in transformer['modes'] if any(abs(m['selector_V']*f-case['mains_V'])<.001 for f in (.9,1.1)))
        profile = next(p for p in base['profiles'] if p['name']==case['load']).copy()
        profile['audio_each_rail_A'] += ADDED_PER_RAIL_A
        jobs.append((case,mode,profile,curve,base['relay']['cold_screen_resistance_ohm'],12.6,
                     veto['extra_positive_raw_A'],veto['extra_regulated_5V_A']))
    return jobs

def main():
    jobs=rectifier_jobs()
    with ProcessPoolExecutor(max_workers=3) as workers:
        runs = [compare(c) for c in workers.map(replay,jobs)]
    present,trial = (summary(runs,name) for name in ('present','separate_U5_trial'))
    assert len(runs)==36 and sum(len(c['rows']) for c in runs)==72
    assert present['U4_input_min_V']<13 and present['hottest_junction_C']['U7']>97
    assert trial['U4_input_min_V']>=13 and trial['U5_input_min_V']>=8 and max(trial['hottest_junction_C'].values())<97
    report=dict(checkpoint='CB-134', extra_per_rail_A=ADDED_PER_RAIL_A, inlet_C=70,
                present=present,separate_U5_trial=trial, positive_raw_min_V=min(c['positive_V']['min'] for c in runs),
                negative_raw_min_magnitude_V=min(c['negative_V']['min'] for c in runs),
                max_winding_rms_A=max(c['winding_rms_A'] for c in runs),
                limitations='Extra 20 mA per rail is a load scenario. Three-sink fit, thermal coefficients, covered airflow and silicon behavior remain unmeasured.',
                cases=runs)
    (RESULTS/'main-audio-load.json').write_text(json.dumps(report,indent=2)+'\n')
    print(present,trial)

if __name__=='__main__':
    main()
