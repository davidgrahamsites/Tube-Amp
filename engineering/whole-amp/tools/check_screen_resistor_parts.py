"""Test catalogue 1.5 kΩ + 1.8 kΩ dump parts and the 1.8 kΩ EL34 feed parts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import combinations_with_replacement, product
import json
from math import exp,log

from check_pa_dump_return import reservoir
from check_screen_dump_energy import simulate
from check_screen_feed_guard import SIM, read_model, replay, steady_fault


FACTORS=(.92,1.08)
RAW=510.


def energy(job,model,pa,step=2e-4):
    feeds,dump,choke,pre=job
    opts=dict(step=step,raw_V=RAW,pa=pa,resistors=(feeds,dump))
    trace=simulate(len(feeds),pre,choke,.04,model,**opts)
    return dict(feed_ohm=feeds,dump_ohm=dump,choke_A=choke,preamp_reverse=pre,summary=trace)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('us1m')
    model=read_model(parser.parse_args().us1m)
    earlier=json.loads((SIM/'pa-dump-return.json').read_text())
    pa=reservoir('both_blockers_shorted',350,earlier['PA_cap_F'],earlier['fixed_feed_min_ohm'])
    guard=json.loads((SIM/'screen-guard-drive.json').read_text())
    feed_values=[1800*x for x in FACTORS]
    dumps=list(product((1500*x for x in FACTORS),(1800*x for x in FACTORS)))
    circuits=[(f,d) for n in (1,2) for f in combinations_with_replacement(feed_values,n) for d in dumps]
    static=[steady_fault(f,d,RAW) for f,d in circuits]
    jobs=[(*circuit,choke,pre) for circuit in circuits for choke,pre in product((0,.288),(False,True))]
    with ProcessPoolExecutor(max_workers=3) as pool:
        solve=partial(energy,model=model,pa=pa)
        rows=list(pool.map(solve,jobs))
        hot={max(range(len(rows)),key=lambda i:rows[i]['summary'][k]) for k in ('dump_J_hot_half','feed_J_each','max_raw_V')}
        fine=list(pool.map(partial(solve,step=5e-5),[jobs[i] for i in sorted(hot)]))
    for i,row in zip(sorted(hot),fine):
        for k in ('feed_J_each','dump_J_hot_half','max_raw_V'):
            assert abs(row['summary'][k]-rows[i]['summary'][k])<.01
    # The choke can overshoot the source after isolation. Cover the observed
    # ceiling with an explicit separate 515 V input for the guard and hot fault.
    assert max(r['summary']['max_raw_V'] for r in rows+fine)<515
    check_raw=515.
    hot_static=[steady_fault(f,d,check_raw) for f,d in circuits]
    timing=[]
    late=guard['trip_window_V'][1]
    start=guard['raw_for_timing_V']
    for legs,delay in product((1,2),(guard['total_delay_s'],100e-6,200e-6)):
        tau=min(feed_values)/legs*297e-9
        bound=check_raw-(check_raw-start)*exp(-delay/tau)+2.7
        limit=tau*log((check_raw-start)/(check_raw-447.3))
        circuit=replay(model,legs,delay,late,minimum_feed_ohm=min(feed_values),raw=check_raw,
                       dump_ohm=max(map(sum,dumps)),divider_ohm=4.0249e6,overdrive_V=start-late)
        timing.append(dict(feeds=legs,delay_s=delay,peak_pin_to_cathode_V=bound,deadline_s=limit,replay=circuit))
    (SIM/'screen-resistor-parts.json').write_text(json.dumps(dict(checkpoint='CB-317',hardware_verified=False,
        parts={'HSA501K8J':'two EL34 screen feeds and one dump resistor','HSA501K5J':'second series dump resistor'},
        assumed_resistance_factors=FACTORS,source_V=RAW,timing_and_static_sensitivity_V=check_raw,
        held_scr=True,gate_timing=timing,static_at_source=static,static_at_515V=hot_static,
        energy_trials=rows,refined_indices=sorted(hot),refinements=fine),indent=1,allow_nan=False)+'\n')
