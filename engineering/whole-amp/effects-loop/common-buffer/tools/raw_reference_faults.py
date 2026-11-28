"""CB-094. Separate the two raw overvoltage references and bound single branch failures."""
from itertools import product
import json

from output_thermal_budget import RESULTS
from raw_window import run, sense_bounds

ARM = (.997,1.003)
REF = (2.4775,2.5225)
FAULTS = ('intact','shunt open','shunt short','feed open','one feed short','bleed open','bleed short')


def branch(primary, fault):
    volts, currents = [], []
    for supply,feed,bleed,load,inject,post,vr in product((4.75,5.25),(.99,1.01),(.99,1.01),
                                                         ARM, ARM, (0,5.5), REF):
        gfeed = 0 if fault=='feed open' else 1/(1240*feed*(1 if fault=='one feed short' else 2))
        gbleed = 0 if fault=='bleed open' else 1/(6800*bleed)
        gload = 1/(20000*load) if primary else 0
        ginject = 1/(300000*inject) if primary else 0
        for bias in (-60e-9,60e-9):
            source = supply*gfeed + post*ginject + bias
            total = gfeed+gbleed+gload+ginject
            available = source-vr*total
            if fault in ('bleed short','shunt short'):
                v = 0
            elif fault in ('shunt open','feed open'):
                v = max(0,source/total)
            elif available >= 65e-6:
                # A fault can drive above 1 mA. Allocate extra 10 mV for the
                # manufacturer's higher-current load regulation interval in that row.
                v = vr if available <= .001 else vr + (.010 if vr>2.5 else -.010)
            else:
                raise RuntimeError('Bias below the specified operating range')
            volts.append(v)
            currents.append(available)
    return dict(min_V=min(volts),max_V=max(volts),available_min_A=min(currents),available_max_A=max(currents))


def assess():
    rows = []
    for affected,fault in [('primary','intact')]+list(product(('primary','secondary'),FAULTS[1:])):
        refs = [branch(name=='primary',fault if name==affected else 'intact') for name in ('primary','secondary')]
        for rail in (340,450,475,550):
            lo,hi = sense_bounds(rail,460800,2500,ARM,60e-9)
            # A trip from either high comparator suffices. This test deliberately
            # gives no protection credit to the lower comparator or the bypass logic.
            trip = [lo > r['max_V']+.006 for r in refs]
            rows.append(dict(branch=affected,fault=fault,raw_V=rail,pin_range_V=[lo,hi],
                             reference_bounds_V=[[r['min_V'],r['max_V']] for r in refs],
                             guaranteed_upper_veto=any(trip),primary_guaranteed_upper_veto=trip[0]))
    return dict(reference='LM4040AIM3-2.5/NOPB',normal=[branch(True,'intact'),branch(False,'intact')],
                window=run(57600,8,ARM,60e-9),faults=rows)


if __name__ == '__main__':
    (RESULTS/'raw-reference-faults.json').write_text(json.dumps(assess(),indent=1)+'\n')
