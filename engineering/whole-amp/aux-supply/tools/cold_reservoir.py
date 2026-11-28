"""CB-036. Compare one and two actual Nichicon LGU 22,000 uF reservoirs per rail."""
from functools import partial
from itertools import product
import json
import math
import multiprocessing

from bridge_charger_load import evaluate, thermal


def bank_esr(count, hz, cold):
    # LGU series: 35 V tan delta 0.35 @ 120 Hz, 20 C; Z ratio at -25 C <= 4 @ 120 Hz.
    x = 1/(2*math.pi*hz*.022*.8)
    return (4*x*math.hypot(1,.35) if cold else x*.35)/count


def cases():
    reference=json.loads((thermal.MODULE/'results/guard-transformer.json').read_text())
    for count,mode,reg,line,profile,frac,heavy,amps,corner in product(
            (1,2),reference['modes'],(.75,1.25),(.9,1.1),reference['baseline']['profiles'],
            (.8,1.2),(False,True),(0,.115),('warm120','cold120','cold100')):
        esr=bank_esr(count,100 if corner=='cold100' else 120,corner!='warm120')
        nominal=count*22000
        yield ('split',amps,0,nominal*frac,mode,line,reg,profile,heavy,nominal,esr)


if __name__=='__main__':
    specs=list(cases())
    with multiprocessing.get_context('spawn').Pool(4) as pool:
        rows=pool.map(partial(evaluate,stop_s=2.4,max_step_s=40e-6),specs)
    # Recheck the cases closest to each operating limit at half the timestep.
    indices=set()
    for count,corner in product((1,2),('warm120','cold120','cold100')):
        target=bank_esr(count,100 if corner=='cold100' else 120,corner!='warm120')
        group=[i for i,r in enumerate(rows) if r['nominal_uF']==count*22000 and r['ESR_ohm']==target]
        for key in (lambda r:r['positive_V']['min'],lambda r:r['negative_magnitude_V']['min'],
                    lambda r:-max(r['peak_junctions_C'].values()),lambda r:-r['steady_drift_V']):
            indices.add(min(group,key=lambda i:key(rows[i])))
    with multiprocessing.get_context('spawn').Pool(4) as pool:
        indices=sorted(indices)
        refined=pool.map(partial(evaluate,stop_s=3.6,max_step_s=20e-6),[specs[i] for i in indices])

    # Record the original 0.6 s window for the case with largest drift in each bank/corner.
    with multiprocessing.get_context('spawn').Pool(4) as pool:
        early=pool.map(evaluate,[specs[i] for i in indices])
    result=dict(early_examples=early,part='LGU1V223MELC',source='https://www.nichicon.com/getmedia/4735e743-af02-407c-a2c0-b44085eba533/e-lgu.pdf',
                scope='Rated 120 Hz room-temperature loss tangent and cold impedance ratio. Whole cold '
                      'impedance used as resistance. Applying the same factors at 100 Hz is an engineering '
                      'stress assumption. Leakage allowance 0.01CV microampere per can; ideal equal sharing.',
                stop_s=2.4,step_s=40e-6,refined_stop_s=3.6,refined_step_s=20e-6,
                refined_indices=indices,refined=refined,rows=rows)
    (thermal.MODULE/'results/cold-reservoir.json').write_text(json.dumps(result,indent=1)+'\n')
