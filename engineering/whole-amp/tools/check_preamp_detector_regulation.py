"""Replay the floating regulator's minimum load with both discharge sense branches."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

SIM = Path(__file__).resolve().parents[1]/'simulation'
HD = SIM.parents[1]/'component-selection/heater-divider-rating'
sys.path.insert(0,str(HD/'tools'))
import series_protection as series
from detector_candidate import base_config


def main():
    contract_path = HD/'series-contract.json'
    contract = json.loads(contract_path.read_text())
    monitor = json.loads((HD/'detector-contract.json').read_text())
    base = base_config(monitor)
    reset = json.loads((HD/'reset-contract.json').read_text())
    cutoff = json.loads((SIM/'preamp-cut-driver.json').read_text())
    old_sense = reset['sense_upper_ohm']+reset['sense_lower_ohm']
    # Keep this exactly aligned with check_preamp_guard_audio.attach.
    new_sense = 1186200.
    detector = json.loads((SIM/'preamp-low-sense.json').read_text())
    minimum,maximum = detector['audio_load_bounds_ohm']
    top_min = detector['top_each_bounds_ohm'][0]
    # Include a conservatively grounded tap for the strongest possible load
    # with one upper resistor short. An open leg doubles the weak-load bound.
    short_leg = 1/(1/(2*top_min)+1/(3*top_min))
    states = [('intact_strong',minimum,contract['faults']),('intact_weak',maximum,contract['faults']),
              ('one_leg_open',2*maximum,['none']),('one_upper_short',short_leg,['none'])]
    rows = []
    for detector_state,resistance,faults in states:
        working = deepcopy(contract)
        working['topology']['preload_ohm']=resistance
        for raw,profile,cold,fault,index,switch_r in product(contract['input_V'],contract['profiles'],
                    contract['cold'],faults,range(len(contract['sensitivity'])),(.001,12.5)):
            case = dict(vin=raw,profile=profile,cold=cold,fault=fault,
                        sensitivity=contract['sensitivity'][index],preload=True,seed=True)
            deck = series.build(working,base,**case)
            supply = f'VIN IN 0 {raw}\n'
            assert deck.count(supply)==1
            deck = deck.replace(supply,f'VIN RAW 0 {raw}\nRcut RAW IN {switch_r:g}\n')
            deck = deck.replace('\n.end\n',f'\nRoldSense OUT 0 {old_sense:g}\nRcutSense OUT 0 {new_sense:g}\n.end\n')
            nodes = series.p.op(deck,series.NODES)
            m = series.measure(nodes,working,base,profile,cold,case['sensitivity'],True)
            residual = m['output_KCL_A']-nodes['out']*(1/old_sense+1/new_sense)
            rows.append(dict(detector=detector_state,resistance_ohm=resistance,raw_V=raw,
                             profile=profile,cold=cold,pass_fault=fault,sensitivity_index=index,
                             cutoff_ohm=switch_r,regulated_V=nodes['out'],regulator_current_A=m['regulator_output_A'],
                             differential_V=m['regulator_delta_V'],KCL_A=residual,
                             max_gate_V=max(abs(v) for v in m['gate_source_V']),deck_sha256=sha256(deck.encode()).hexdigest()))
    summary = {}
    for state,_,_ in states:
        group = [r for r in rows if r['detector']==state]
        summary[state] = dict(cases=len(group),minimum_regulator_A=min(r['regulator_current_A'] for r in group),
                              maximum_output_V=max(r['regulated_V'] for r in group),
                              maximum_differential_V=max(r['differential_V'] for r in group))
    minimum_required=contract['minimum_regulator_output_A']
    violations = [r for r in rows if abs(r['KCL_A'])>contract['output_KCL_tolerance_A']
                  or r['regulator_current_A']<minimum_required or r['differential_V']>40
                  or r['regulated_V']>=300 or r['max_gate_V']>=20]
    result=dict(checkpoint='CB-355',hardware_verified=False,minimum_required_A=minimum_required,
                programmed_lower_ohm=monitor['Rlower_candidate_ohm'],readback_ohm=[old_sense,new_sense],
                earliest_independent_trip_V=min(cutoff['allocated_rising_V']),
                summaries=summary,failed_cases=violations,rows=rows,
                max_residual_A=max(abs(r['KCL_A']) for r in rows),
                input_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                (contract_path,HD/contract['prior_contract'],HD/'tools/series_protection.py',
                 HD/'tools/pass_topology.py',HD/'tools/detector_candidate.py',HD/'reset-contract.json',
                 HD/'detector-contract.json',SIM/'preamp-cut-driver.json',SIM/'preamp-low-sense.json')},
                scope='Use the current 42.2 kohm regulator program, both overvoltage sense loads, and the '
                      'series cutoff cold/hot resistance brackets. The HD-007 regulator fixture retains its floating reference macromodels, '
                      'cold and warm loads, device spreads and two separate pass-short faults. '
                      'Intact detector loading covers both extremes at every pass fault. Failed detector '
                      'parts are checked with both pass devices healthy. Startup, stability, MOSFET DC safe '
                      'operating area and physical junction temperatures require separate evidence.')
    (SIM/'preamp-detector-regulation.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
