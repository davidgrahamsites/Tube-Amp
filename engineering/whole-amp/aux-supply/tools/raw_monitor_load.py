"""CB-096. Load the auxiliary cascade with both raw references and the qualified bypass witness."""
from itertools import product
import json
import multiprocessing

from cascade_heat import run as coupled
from logic_heatsink import CASES, JC, MODULE


def assess(spec):
    row,mode,profile,curve,series = spec
    # Apply the additional regulated load to the original profile so both the
    # winding model and the cascade thermal currents see it exactly once.
    profile = dict(profile,logic_5V_A=profile['logic_5V_A']+.008)
    # Keep the regulator model's raw waveform, losses and branch current together.
    from unittest.mock import patch
    import cascade_heat
    evidence={}
    original = cascade_heat.trial
    def capture(args):
        result = original(args)
        evidence.update(result)
        return result
    with patch.object(cascade_heat,'trial',capture):
        thermal=coupled((row,mode,profile,curve,series))
    results=[]
    for option in thermal['options']:
        if (option['U4_ohm'],option['U5_ohm']) != (7.8,20):
            continue
        base=option['junctions_C']
        watts={ic:(base['poor_contact_3K_W'][ic]-base['normal_60C'][ic])/2 for ic in JC}
        common=sum(w for ic,w in watts.items() if ic!='U5')
        for case,(air,sink,contact) in CASES.items():
            temp={ic:air+sink*common+(JC[ic]+contact)*watts[ic] for ic in ('U4','U6','U7')}
            temp['U5']=air+(25+JC['U5']+contact)*watts['U5']
            results.append(dict(case=case,tolerance=option['total_tolerance'],junction_C=temp,
                U4_min_V=option['U4_min_V'],U5_min_V=option['U5_min_V'],
                U4_resistor_W=option['U4_resistor_W'],U5_resistor_W=option['U5_resistor_W']))
    return dict(deck=evidence['hash'],curve=curve,load=profile['name'],mains_V=evidence['mains_V'],
                positive=evidence['positive_V'],negative=evidence['negative_magnitude_V'],
                winding_rms_A=evidence['winding_rms_A'],kcl_error_A=evidence['kcl_error_A'],thermal=results)


if __name__=='__main__':
    source=json.loads((MODULE/'results/rail-power-budget.json').read_text())['refined']
    ref=json.loads((MODULE/'results/guard-transformer.json').read_text())
    jobs=[]
    for row,curve in product(source,('25C_max_points','125C_max_points','cold_extra_150mV','light_drop_sensitivity')):
        mode=next(m for m in ref['modes'] if any(abs(m['selector_V']*f-row['mains_V'])<.001 for f in (.9,1.1)))
        profile=next(p for p in ref['baseline']['profiles'] if p['name']==row['load'])
        jobs.append((row,mode,profile,curve,6.8))
    with multiprocessing.get_context('spawn').Pool(3) as pool:
        rows=pool.map(assess,jobs)
    (MODULE/'results/raw-monitor-load.json').write_text(json.dumps(dict(increment_A=.008,rows=rows),indent=1)+'\n')
