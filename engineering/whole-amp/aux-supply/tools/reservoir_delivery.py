"""Resolve charging and load conductors around a remote, centre-tapped reservoir bank."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from unittest.mock import patch

import numpy as np
from bridge_trace_drop import equivalent_arms, insert
from loaded_bridge_feed import ACTUAL
from main_audio_load import RESULTS, rectifier_jobs, compare
from split_regulator_sinks import evaluate as sink_junctions
from screen_envelope import spice
from veto_supply_load import replay

FOIL_UM = 70
# Each charge entry covers a complete branch, including its new takeoff copper.
# The two load feeds and their common return each have the stated delivery budget.
TRIALS = (
    ('Nichicon', .003, .010, None, None),
    ('Nichicon', .005, .010, None, None),
    ('KEMET room', .005, .010, .012, .006),
    ('KEMET stress', .005, .010, .18, .018),
)
ENDS = {'IP': ('load_p', 'load_g', 'rawp', '0'),
        'IN': ('load_g', 'load_n', '0', 'rawn')}


def delivery_resistances(delivery):
    if isinstance(delivery,(list,tuple)):
        assert len(delivery)==3 and min(delivery)>0
        return delivery
    return (delivery,)*3


def bank_deck(source, leakage, delivery):
    rpos,rneg,rground=delivery_resistances(delivery)
    lines = []
    demands = {}
    for line in source.splitlines():
        words = line.split()
        if words and words[0] in ENDS:
            ref = words[0]
            a, b, bank_a, bank_b = ENDS[ref]
            assert words[1:3] == [bank_a, bank_b] and words[-1].endswith(')')
            current = float(words[-1][:-1])
            demands[ref] = current - leakage
            assert demands[ref] > 0
            ramp = ' '.join(words[3:-1])
            lines.append(f'{ref} {a} {b} {ramp} {demands[ref]:.12g})')
            if leakage:
                lines.append(f'{ref}bank {bank_a} {bank_b} {ramp} {leakage:.12g})')
        else:
            if line == '.end':
                lines.extend((f'RdeliveryP rawp load_p {rpos}',
                              f'RdeliveryN rawn load_n {rneg}',
                              f'RdeliveryG 0 load_g {rground}'))
            if line.startswith('.save '):
                line += ' v(load_p) v(load_n) v(load_g) v(bridge_p) v(bridge_n)'
            lines.append(line)
    assert demands.keys() == ENDS.keys()
    return '\n'.join(lines) + '\n', demands


def test_case(args, *, include_feed_inputs=False, bridge_arms=None, charge_common=(0.,0.)):
    job, config = args
    name, charge, delivery, esr, leak = config
    original, *rest = job
    case = original.copy()
    if esr is not None:
        case.update(nominal_uF=47000, reservoir_uF=47000*case['reservoir_uF']/case['nominal_uF'],
                    ESR_ohm=esr, leakage_A_each=leak if case['heavy'] else 0.)
    network = json.loads(ACTUAL.read_text())
    _, arms = equivalent_arms(network, FOIL_UM) if bridge_arms is None else bridge_arms
    source_load = spice.load
    receipt = {}

    def load(deck):
        bridge = insert(deck, network, charge+charge_common[0], FOIL_UM, charge, charge,
                        arms_override=bridge_arms, negative_lead_ohm=charge+charge_common[1])
        final, demands = bank_deck(bridge, case['leakage_A_each'], delivery)
        receipt.update(deck_sha256=hashlib.sha256(final.encode()).hexdigest(), load_A=demands)
        source_load(final)

    with patch.object(spice, 'load', load):
        result = replay((case, *rest))
    t = np.array(spice.vector('time'))
    assert abs(t[-1]-6) < 1e-9
    section = slice(int(np.searchsorted(t, 5.8)), None)
    def v(node):
        return np.array(spice.vector('v('+node+')')[section])
    bank_p, bank_n, ground = map(v, ('rawp', 'rawn', 'load_g'))
    local_p = v('load_p') - ground
    local_n = ground - v('load_n')
    ip, ineg = (receipt['load_A'][n] for n in ('IP','IN'))
    # An independent integral-current check also catches a reversed centre return.
    rpos,rneg,rground = delivery_resistances(delivery)
    for actual, expected in ((ground, rground*(ip-ineg)),
                             (bank_p-local_p, rpos*ip+ground),
                             (local_n+bank_n, ground-rneg*ineg)):
        assert np.max(np.abs(actual-expected)) < 2e-6
    dt = np.diff(t[section])
    def mean(x):
        return float(np.dot((x[:-1]+x[1:])*.5,dt)/sum(dt))
    cap_rms = max(mean(((v(raw)-v(cap))/case['ESR_ohm'])**2)**.5
                  for raw, cap in (('rawp','cp'),('rawn','cn')))
    dice = {}
    for diode, (a,k) in enumerate((('ac1','bridge_p'),('ac2','bridge_p'),
                                   ('bridge_n','ac1'),('bridge_n','ac2')), 201):
        ref = 'D'+str(diode)
        amps = np.array(spice.vector('@d'+str(diode)+'[id]'))
        current = amps[section]
        die_v = v(a)-v(k)-current*arms[ref]
        dice[ref] = dict(steady_W=mean(die_v*current), peak_zero_phase_A=float(max(amps)),
                         reverse_steady_V=float(-min(die_v)))
    midpoint = .01724*(1+.00393*80)*network['feed_pair_length_mm']/(FOIL_UM*network['feed_pair_width_mm'])
    u4_min = min(min(local_p) - r['U4_input_A']*(7.2*(1+r['tolerance'])+midpoint) for r in result['rows'])
    junctions = []
    feeds = []
    for row in compare(result)['rows']:
        watts = row['present']['watts'].copy()
        watts['U4'] += .2*(1-row['tolerance'])*row['U4_input_A']**2
        # Upper-bound the effect of the moving return. Assign the entire
        # respective delivery current to each regulator for a positive gain.
        for ref in ('U4','U6'):
            watts[ref] += max(0., mean(local_p-bank_p))*ip
        watts['U7'] += max(0., mean(local_n+bank_n))*ineg
        temps = sink_junctions(watts,70,2.1,3.1,1,.5)
        for ref in ('U4','U7'):
            temps[ref] -= .25*watts[ref]
        junctions.append(temps)
        feeds.append(dict(tolerance=row['tolerance'], U4_input_A=row['U4_input_A'],
                          base_watts=watts))
    thermal = {ref:max(t[ref] for t in junctions) for ref in junctions[0]}
    if include_feed_inputs:
        receipt['feed_inputs'] = feeds
        receipt['U5_input_min_V'] = min(r['present']['U5_input_min_V'] for r in result['rows'])
    return dict(receipt, junction_upper_C=thermal, curve=result['curve'], mains_V=result['mains_V'], load=result['load'],
                capacitance_uF=case['reservoir_uF'], ESR_ohm=case['ESR_ohm'], bank_leakage_A=case['leakage_A_each'],
                bank_positive_min_V=float(min(bank_p)), board_positive_min_V=float(min(local_p)), board_positive_max_V=float(max(local_p)),
                board_negative_min_V=float(min(local_n)), board_negative_max_V=float(max(local_n)), ground_offset_V=mean(ground),
                U4_min_V=float(u4_min), winding_rms_A=result['winding_rms_A'], bank_ripple_rms_A=cap_rms,
                diodes=dice, kcl_error_A=result['kcl_error_A'])


def main():
    charge_model = json.loads((RESULTS/'loaded-bridge-feed.json').read_text())
    assert hashlib.sha256(ACTUAL.read_bytes()).hexdigest()==charge_model['copper_model_sha256']
    scenarios = []
    jobs = rectifier_jobs()
    with ProcessPoolExecutor(max_workers=3) as workers:
        for config in TRIALS:
            rows = list(workers.map(test_case, [(job,config) for job in jobs]))
            assert len(rows)==36 and max(row['kcl_error_A'] for row in rows)<1e-5
            name, charge, delivery, esr, leak = config
            if name=='Nichicon':
                baseline = next(s for s in charge_model['scenarios'] if s['foil_um']==FOIL_UM and
                                s['each_winding_lead_ohm']==charge and s['each_raw_feeder_ohm']==charge)
                assert max(abs(r['bank_positive_min_V']-prior['positive_min_V']) for r,prior in zip(rows,baseline['rows']))<.0001
            bounds = {key:(min if 'min_' in key else max)(r[key] for r in rows)
                      for key in ('board_positive_min_V','board_positive_max_V','board_negative_min_V',
                                  'board_negative_max_V','U4_min_V','bank_ripple_rms_A','winding_rms_A')}
            passes = (bounds['board_positive_min_V']>=16 and bounds['board_negative_min_V']>=17.5
                      and bounds['U4_min_V']>=13 and bounds['board_positive_max_V']<=27
                      and bounds['board_negative_max_V']<=30 and bounds['winding_rms_A']<=1.67)
            scenarios.append(dict(bank=name, each_charging_branch_ohm=charge, each_delivery_branch_ohm=delivery,
                                  bank_esr_override_ohm=esr, heavy_leakage_override_A=leak,
                                  extremes=bounds, sampled_rail_and_winding_pass=bool(passes), cases=rows))
            print(name,charge,bounds,passes,flush=True)
    report = dict(checkpoint='CB-139', bridge_geometry_sha256=charge_model['copper_model_sha256'],
                  source='https://search.kemet.com/download/specsheet/ALS30A473KE040',
                  conditions='Five charging and three delivery resistances. Constant-current load after the ramp. Leakage at the bank. Reverse leakage remains the inherited imposed load approximation. KEMET stress is an assumed ESR and leakage, not a guaranteed temperature characteristic. Ripple is per rail. No harness inductance, winding saturation, physical temperatures, or fault-contact qualification.',
                  scenarios=scenarios)
    (RESULTS/'reservoir-delivery.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
