"""CB-022. Apply floating-charger input loads directly to the raw transformer rails."""
from itertools import product
from unittest.mock import patch
import json
import math
import multiprocessing
import sys

import guard_transformer as transformer
import screen_envelope as envelope
import u4_margin as thermal


def evaluate(spec, *, stop_s=None, max_step_s=None, negative_charger_A=None, leakage_bound_A=None,
             u4_series_ohm=6.8):
    placement, amps, size, cap, mode, line, factor, profile, *corner = spec
    heavy = not corner or corner[0]
    c = json.loads((thermal.MODULE/'envelope-contract.json').read_text())
    if stop_s is not None:
        c['simulation'].update(stop_s=stop_s, measure_start_s=stop_s-.2)
    if max_step_s is not None:
        c['simulation']['max_step_s']=max_step_s
    prior = json.loads((thermal.MODULE/'results/guard-transformer.json').read_text())
    c['relay_min_resistance_ohm'] = prior['baseline']['relay']['cold_screen_resistance_ohm']
    c['thermal_output_bound_V'].update(U4=11.4, U6=14.5, U7=14.25)
    direct, logic, audio = transformer.BUDGETS['optical_guard']
    nominal_cap = corner[1] if len(corner)>1 else cap/.8
    if len(corner)>2:
        c['reservoir_esr_ohm']=corner[2]
    leakage_limit = nominal_cap*35*.01e-6 if leakage_bound_A is None else leakage_bound_A
    leakage = leakage_limit if heavy else 0
    c['iq_A'].update(U4=.025+leakage, U5=.0095, U6=.0105+thermal.PRELOAD, U7=.006+leakage)
    if not heavy:
        direct, logic, audio = .001, -.020, 0
        c['iq_A'].update(U4=.001, U5=.0095, U6=.00125, U7=.001)
    extras = .0013+.025 if heavy else 0
    budget = {'charger': (direct+extras, logic+.020, audio)}
    with patch.dict(transformer.BUDGETS, budget):
        case = transformer.make_case(c, transformer.TRANSFORMERS[size], mode, line, cap, profile, 'charger', factor)
    pos, neg = {'off':(0,0), 'positive':(2*amps,0), 'split':(amps,amps), 'negative':(0,2*amps)}[placement]
    if negative_charger_A is not None:
        assert placement == "split"
        neg = negative_charger_A
    currents = envelope.currents

    def raw(contract, load):
        out, p, n = currents(contract, load)
        return out, p+pos, n+neg

    with patch.object(envelope, 'currents', raw):
        r = transformer.measure(c, case, c['simulation']['max_step_s'])
    t = envelope.spice.vector('time')
    first = next(i for i,v in enumerate(t) if v >= c['simulation']['measure_start_s'])
    ripple = {}
    for raw_node, cap_node in (('rawp','cp'),('rawn','cn')):
        raw_v = envelope.spice.vector('v('+raw_node+')')[first:]
        cap_v = envelope.spice.vector('v('+cap_node+')')[first:]
        i2 = [((a-b)/c['reservoir_esr_ohm'])**2 for a,b in zip(raw_v,cap_v)]
        ripple[raw_node] = math.sqrt(envelope.average(t[first:],i2))
    out = currents(c, case['load'])[0]
    j = dict(positive_V=r['positive_V'], ground_A=dict(U4=.025 if heavy else .001,U5=.0095), logic_A=out['U5'],
             direct_12V_A=out['U4']-out['U5']-.0095-(.025 if heavy else 0),
             fixed_W=dict(U6=r['regulator_W']['U6']-(thermal.PRELOAD if heavy else .001)*14.5,
                          U7=r['regulator_W']['U7']-leakage*r['negative_V']['mean']))
    heat = thermal.heat(j, c, 'cascade', u4_series_ohm*.95, 0)[0]
    u4 = thermal.heat(j, c, 'cascade', u4_series_ohm, 0)[2]['U4'][0]
    temperatures = {name:max(thermal.junctions(heat,dict(thermal.JC,U4=3),*spec).values())
                    for name,spec in thermal.FAULTS.items()}
    vp, vn = r['positive_V'], r['negative_V']
    return dict(steady_drift_V=r['steady_drift_V'],placement=placement, charger_input_A_each=amps, transformer=transformer.TRANSFORMERS[size]['mpn'],
                reservoir_uF=cap, ESR_ohm=c['reservoir_esr_ohm'], nominal_uF=nominal_cap, leakage_A_each=leakage, ripple_rms_A=ripple,
                zero_phase_start_peak_A=r['zero_phase_start_peak_winding_A'], heavy=heavy, mains_V=line*mode['selector_V'], regulation_factor=factor, load=profile['name'],
                positive_V=vp, negative_magnitude_V=vn, winding_rms_A=r['half_winding_rms_A'], U4_min_V=u4,
                peak_junctions_C=temperatures, hash=r['deck_sha256'], kcl_error_A=r['kcl_max_error_A'],
                passed=(vp['min']>=16 and vp['max']<=27 and vn['min']>=17.5 and vn['max']<=30 and u4>=13
                        and r['half_winding_rms_A']<=transformer.TRANSFORMERS[size]['series_current_A']
                        and max(temperatures.values())<=100))


if __name__ == '__main__':
    prior = json.loads((thermal.MODULE/'results/guard-transformer.json').read_text())
    # Test low-line heavy loading first. The separate no-charger case checks the previous design.
    configs=[('off',0,0,3760)]
    configs.extend(product(('positive','split','negative'),(.12,.25),(0,1),(3760,6560)))
    cases = [(*config, mode, .9, reg, prior['baseline']['profiles'][-1])
             for config,mode,reg in product(configs, prior['modes'], (.75,1.25))]
    filename = 'bridge-charger-load.json'
    if '--limited' in sys.argv:
        filename = 'limited-charger-load.json'
        # Both charger primaries receive a regulated intermediate voltage measured against their own raw rail.
        cases = [('split',amps if charging else 0,0,nominal*frac,mode,line,reg,profile,heavy,nominal)
                 for nominal,amps in ((8200,.055),(10000,.070),(15000,.080))
                 for mode,line,reg,profile,frac,heavy,charging in product(prior['modes'],(.9,1.1),(.75,1.25),
                       prior['baseline']['profiles'],(.8,1.2),(False,True),(False,True))]
    if '--nichicon' in sys.argv:
        filename='nichicon-charger-load.json'
        cases=[('split',amps,0,1e4*frac,mode,line,reg,profile,heavy,10000,esr)
               for mode,line,reg,profile,frac,heavy,amps,esr in product(prior['modes'],(.9,1.1),(.75,1.25),
                       prior['baseline']['profiles'],(.8,1.2),(False,True),(0,.070),(.015,.0581,.15,.71))]
    with multiprocessing.get_context('spawn').Pool(4) as pool:
        rows=pool.map(evaluate,cases)
    (thermal.MODULE/'results'/filename).write_text(json.dumps(dict(
        scope='Imposed raw input budgets per module. Default tests heavy load at low line. Limited mode tests both line endpoints, reservoir extremes and two regulator load budgets.',rows=rows),indent=1)+'\n')
