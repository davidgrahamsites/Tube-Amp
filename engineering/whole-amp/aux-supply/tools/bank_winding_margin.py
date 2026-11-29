"""Test independent winding resistance and resistor tradeoffs with the two-can bank."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from unittest.mock import patch

import guard_transformer
from loaded_bridge_feed import ACTUAL
from reservoir_delivery import RESULTS, rectifier_jobs, test_case
from logic_heatsink import JC


def winding_trial(args):
    job, index, copper_c, ballast = args
    base = guard_transformer.surrogate
    part = guard_transformer.TRANSFORMERS[index]
    def winding(*args):
        source = base(*args)
        # Treat the entire effective winding resistance as copper for this
        # sensitivity. Open-circuit voltage remains fixed at the same factor.
        source['series_ohm_per_half'] *= 1+.00393*(copper_c-25)
        source['series_ohm_per_half'] += ballast
        return source
    case = job[0]
    stress = case['leakage_case']!='warm'
    config = ('KEMET stress' if stress else 'KEMET room',.010,.015,
              .18 if stress else .012,.018 if stress else .006)
    with patch.object(guard_transformer,'TRANSFORMERS',[part]),patch.object(guard_transformer,'surrogate',winding):
        return test_case((job,config))


def feed_trials(rows):
    network = json.loads(ACTUAL.read_text())
    midpoint = .01724*(1+.00393*80)*network['feed_pair_length_mm']/(70*network['feed_pair_width_mm'])
    # Both tolerances in CB-138 have the same input current. Recover that
    # current from the maximum (+8%) series drop present in the stored row.
    out = []
    for right in (1.6,2.2,2.7,3.,3.3):
        u4, temps, heat = [], [], []
        for row in rows:
            current = (row['board_positive_min_V']-row['U4_min_V'])/(7.2*1.08+midpoint)
            assert 0<current<row['load_A']['IP']
            extra = right-1.6
            u4.append(row['U4_min_V']-current*extra*1.08)
            shed = current**2*extra*.92
            t = row['junction_upper_C']
            temps.append(max(t['U4']-shed*(2.10+JC['U4']+.75),
                             *(t[k]-.5*shed for k in ('U5','U6','U7'))))
            heat.append(current**2*right*1.08)
        out.append(dict(R802_ohm=right,feed_ohm=5.6+right,U4_min_V=min(u4),
                        max_junction_C=max(temps),R802_max_W=max(heat)))
    return out


def main():
    configurations = [(0,75.,0.),(1,75.,0.),(1,25.,.047*1.05),(1,75.,.047*1.05)]
    scenarios=[]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for index,copper_c,ballast in configurations:
            jobs=rectifier_jobs()
            rows=list(pool.map(winding_trial,product(jobs,[index],[copper_c],[ballast])))
            feed=feed_trials(rows)
            p=min(r['board_positive_min_V'] for r in rows)
            n=min(r['board_negative_min_V'] for r in rows)
            scenarios.append(dict(part=guard_transformer.TRANSFORMERS[index]['mpn'],winding_C=copper_c,
                                  added_series_ohm_each=ballast,positive_min_V=p,negative_min_magnitude_V=n,
                                  feed=feed,rows=rows))
            print(index,copper_c,ballast,p,n,[(f['feed_ohm'],f['U4_min_V'],f['max_junction_C']) for f in feed],flush=True)
    report=dict(checkpoint='CB-140',scope='Nine inherited limiting load/line cases times four forward curves. 10 mOhm charging, 15 mOhm delivery. Winding resistance drift uses copper coefficient on the entire typical regulation surrogate; this is an engineering sensitivity, not a characterized transformer temperature or guaranteed winding resistance. Series resistor values are trial only. Cooling retains CB-135 two-body targets and 70 C inlet.',
                scenarios=scenarios)
    (RESULTS/'bank-winding-margin.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
