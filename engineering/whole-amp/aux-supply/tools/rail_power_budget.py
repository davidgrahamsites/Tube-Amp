"""CB-039. Bound each charger at its own rail voltage and compare LGU can sizes."""
from functools import partial
from itertools import product
import json
import math
import multiprocessing
import sys

from bridge_charger_load import evaluate, thermal

# 35 V LGU catalogue leakage in mA after 5 minutes at 20 C.
PARTS={15000:('LGU1V153MELC',2.17),18000:('LGU1V183MELC',2.38),22000:('LGU1V223MELC',2.63)}


def trial(spec, stop_s=3.6, step_s=40e-6):
    count,unit_uF,mode,reg,line,profile,frac,heavy,charging,source=spec
    total=count*unit_uF
    # Even at 60 Hz mains apply the same 100 Hz whole-cold-impedance envelope.
    min_cap_F=total*.8e-6
    esr=4*math.hypot(1,.35)/(2*math.pi*100*min_cap_F) if source!='warm' else .35/(2*math.pi*120*min_cap_F)
    assert .01 < esr < .5
    leakage=total*35*.01e-6 if source=='high_leakage' else count*PARTS[unit_uF][1]/1000
    power=1.84 if charging else 0
    args=('split',power/16,0,total*frac,mode,line,reg,profile,heavy,total,esr)
    r=evaluate(args,stop_s=stop_s,max_step_s=step_s,negative_charger_A=power/17.5,leakage_bound_A=leakage)
    r.update(part=PARTS[unit_uF][0],count_per_rail=count,leakage_case=source,
             negative_charger_A=power/17.5,power_allowance_W=power)
    return r


if __name__=='__main__':
    ref=json.loads((thermal.MODULE/'results/guard-transformer.json').read_text())
    # All profiles are included for the 22,000 uF per-can candidate. Other bank
    # sizes use the maximum actuator profile for a like-for-like comparison.
    work=[]
    for bank in ((1,22000),(2,15000),(2,18000),(2,22000)):
        profiles=ref['baseline']['profiles'] if bank==(2,22000) else ref['baseline']['profiles'][-1:]
        for case in product(ref['modes'],(.75,1.25),(.9,1.1),profiles,(.8,1.2),
                            (False,True),(False,True),('warm','cold','high_leakage')):
            work.append((*bank,*case))
    output=thermal.MODULE/'results/rail-power-budget.json'
    if '--refine' in sys.argv:
        rows=json.loads(output.read_text())['rows']
    else:
        with multiprocessing.get_context('spawn').Pool(4) as pool:
            rows=pool.map(trial,work)
    assert len(rows)==len(work)
    selected=set()
    for case in ('warm','cold','high_leakage'):
        group=[i for i,r in enumerate(rows) if r['nominal_uF']==44000 and r['leakage_case']==case]
        for metric in (lambda r:r['positive_V']['min'],lambda r:r['negative_magnitude_V']['min'],
                       lambda r:-max(r['peak_junctions_C'].values()),lambda r:-r['steady_drift_V']):
            selected.add(min(group,key=lambda i:metric(rows[i])))
    indices=sorted(selected)
    with multiprocessing.get_context('spawn').Pool(4) as pool:
        refined=pool.map(partial(trial,stop_s=6.0,step_s=20e-6),[work[i] for i in indices])
    result=dict(scope='Steady input power bounded at 1.84 W per island. Tested constant current at each '
                      'minimum acceptable trough, conditional on converter power behavior. The 100 Hz cold '
                      'impedance and leakage cases are engineering assumptions. Excludes turn-on and magnetic inrush.',rows=rows,refined=refined,refined_indices=indices,refined_stop_s=6,refined_step_s=20e-6)
    output.write_text(json.dumps(result,indent=1)+'\n')
