"""Replay the CB-096 rectifier cases with the new raw and regulated veto loads."""
import argparse
from itertools import product
import json
from math import sqrt
import multiprocessing

from raw_monitor_load import assess
from split_regulator_sinks import MODULE, JC, evaluate

RAW_A = .0057
DIVIDER_A = .00032
CURVES = ('25C_max_points','125C_max_points','cold_extra_150mV','light_drop_sensitivity')


def replay(job):
    case, mode, profile, curve, relay_ohm, relay_voltage, raw_a, logic_a = job
    # The positive charger term is summed into raw only. The negative charger
    # retains its separate prior value. Convert divider current to the existing
    # fractional relay-load representation used by guard_transformer.make_case.
    case = dict(case, charger_input_A_each=case['charger_input_A_each']+raw_a)
    profile = dict(profile, logic_5V_A=profile['logic_5V_A']+logic_a, relays_on=profile['relays_on']+DIVIDER_A*relay_ohm/relay_voltage)
    run = assess((case,mode,profile,curve,6.8))
    rows = []
    for tol in (.05,.08):
        thermal = {r['case']:r for r in run['thermal'] if r['tolerance']==tol}
        base = thermal['normal_60C']
        adjacent = thermal['poor_contact_3K_W']
        watts = {k:(adjacent['junction_C'][k]-base['junction_C'][k])/2 for k in JC}
        i4 = sqrt(base['U4_resistor_W']/(7.8*(1+tol)))
        # CB-097 moves 0.3 ohm from the feed to the pass transistor.
        watts['U4'] += i4*i4*.3*(1-tol)
        rows.append(dict(tolerance=tol,U4_input_min_V=run['positive']['min']-i4*7.5*(1+tol),
                         U5_input_min_V=base['U5_min_V'],U4_input_A=i4,watts=watts,
                         junction_C=evaluate(watts,70,2.5,4.5,1,.5)))
    return dict(curve=curve,deck=run['deck'],load=run['load'],mains_V=run['mains_V'],
                positive_V=run['positive'],negative_V=run['negative'],winding_rms_A=run['winding_rms_A'],
                kcl_error_A=run['kcl_error_A'],rows=rows)


def main():
    parser=argparse.ArgumentParser()
    options=parser.add_mutually_exclusive_group()
    options.add_argument('--bus-witness',action='store_true')
    options.add_argument('--held-reset',action='store_true')
    options.add_argument('--base-clamp',action='store_true')
    options.add_argument('--drain-bleed',action='store_true')
    args=parser.parse_args()
    if args.drain_bleed:
        args.base_clamp=True
    reset=args.held_reset or args.base_clamp
    witness=args.bus_witness or reset
    raw_a,logic_a=(.006,.0015) if witness else (RAW_A,0)
    if reset:
        logic_a += .0001
    if args.base_clamp:
        raw_a += .0028
        logic_a += .005
    if args.drain_bleed:
        # Both bleeds are charged to the maximum raw voltage. Allow separate
        # current through the second divider, switch-gate path and 47 kohm bus bleed.
        raw_a += .0068
        logic_a += .00002
    cases=json.loads((MODULE/'results/rail-power-budget.json').read_text())['refined']
    ref=json.loads((MODULE/'results/guard-transformer.json').read_text())
    contract=json.loads((MODULE/'envelope-contract.json').read_text())
    jobs=[]
    for case,curve in product(cases,CURVES):
        mode=next(m for m in ref['modes'] if any(abs(m['selector_V']*f-case['mains_V'])<.001 for f in (.9,1.1)))
        profile=next(p for p in ref['baseline']['profiles'] if p['name']==case['load'])
        jobs.append((case,mode,profile,curve,ref['baseline']['relay']['cold_screen_resistance_ohm'],
                     contract['relay_voltage_V'],raw_a,logic_a))
    with multiprocessing.get_context('spawn').Pool(3) as pool:
        rows=pool.map(replay,jobs)
    filename='rearm-supply-load.json' if witness else 'veto-supply-load.json'
    result=dict(extra_positive_raw_A=raw_a,extra_regulated_12V_A=DIVIDER_A,rows=rows)
    if witness:
        result['extra_regulated_5V_A']=logic_a
    if reset:
        filename='clamp-supply-load.json' if args.base_clamp else 'reset-supply-load.json'
        if args.drain_bleed:
            filename='reservoir-bleed-supply.json'
        for record in rows:
            for sample in record['rows']:
                watts=sample['watts']
                targets=evaluate(watts,70,2.25,4.15,1,.5)
                for device in ('U4','U7'):
                    targets[device]-=.25*watts[device]
                sample['CB115_target_junction_C']=targets
                if args.base_clamp:
                    # The +12 V regulated rail has an 11.4 V lower bound.
                    # Keep the original resistor and its failed U5 trough in each row.
                    tol=sample['tolerance']
                    i5=(11.4-sample['U5_input_min_V'])/(20*(1+tol))
                    for ohms, label in ((18, 'U5_18ohm'), (19.1, 'U5_19p1ohm')):
                        revised=dict(watts)
                        revised['U5']+=(20-ohms)*(1-tol)*i5**2
                        temperatures=evaluate(revised,70,2.25,4.15,1,.5)
                        for part in ('U4','U7'):
                            temperatures[part]-=.25*revised[part]
                        sample[label]=dict(input_min_V=11.4-i5*ohms*(1+tol),
                                           resistor_max_W=i5**2*ohms*(1+tol),
                                           junction_C=temperatures)
                    if args.drain_bleed:
                        # Evaluate both E24 series pairs at each saved branch current.
                        for r4, label in ((7.2,'U4_7p2_U5_19p1'), (7.4,'U4_7p4_U5_19p1')):
                            drop=7.5-r4
                            revised=dict(watts)
                            revised['U4']+=drop*(1-tol)*sample['U4_input_A']**2
                            revised['U5']+=.9*(1-tol)*i5**2
                            temperatures=evaluate(revised,70,2.25,4.15,1,.5)
                            for part in ('U4','U7'):
                                temperatures[part]-=.25*revised[part]
                            sample[label]=dict(
                                U4_input_min_V=sample['U4_input_min_V']+drop*(1+tol)*sample['U4_input_A'],
                                U5_input_min_V=sample['U5_19p1ohm']['input_min_V'],
                                resistor_pair_max_W=r4*(1+tol)*sample['U4_input_A']**2,
                                junction_C=temperatures)
    (MODULE/'results'/filename).write_text(json.dumps(result,indent=1)+'\n')


if __name__=='__main__':
    main()
