"""CB-108. Compare actual regulator heat allocations and reciprocal thermal coupling."""
from collections import defaultdict
from math import isclose
import json

from logic_heatsink import CASES, JC, MODULE

MAIN = ('U4','U6','U7')
SECOND = ('U5','U6','U7')
LIMIT = 100.


def evaluate(w, air, main_sa, secondary_sa, contact, mutual):
    """Self and transfer thermal resistance to one reference ambient, in K/W."""
    other = sum(w[k] for k in SECOND)
    at_base = {'U4': air + main_sa*w['U4'] + mutual*other}
    at_base.update({k:air + secondary_sa*other + mutual*w['U4'] for k in SECOND})
    return {k:at_base[k]+(JC[k]+contact)*p for k,p in w.items()}


def run():
    inputs = json.loads((MODULE/'results/monitor-u4-margin.json').read_text())['rows']
    by_case = defaultdict(dict)
    for r in inputs:
        group = by_case[r['deck'],r['tolerance']]
        old = group.setdefault(r['case'],r['junction_C'])
        assert old == r['junction_C']
    rows = []
    for (deck,tol),temps in by_case.items():
        watts = {k:(temps['poor_contact_3K_W'][k]-temps['normal_60C'][k])/2 for k in JC}
        common = sum(watts[k] for k in MAIN)
        other = sum(watts[k] for k in SECOND)
        assert all(p>0 for p in watts.values())
        for case, (air,sa,contact) in CASES.items():
            for k in JC:
                rise = 25*watts[k] if k=='U5' else sa*common
                expected = air+rise+(JC[k]+contact)*watts[k]
                assert isclose(temps[case][k],expected,abs_tol=1e-8)
        prior_combined = 70+3*common+4*watts['U4']
        trials = {case:evaluate(watts,air,sa,5,contact,0)
                  for case,(air,sa,contact) in CASES.items()}
        for sa,sb,mutual in ((3,5,0),(3,5,.25),(3,5,.5),(2.5,4.5,.5)):
            trials[f'70C_{sa}_{sb}_{mutual}'] = evaluate(watts,70,sa,sb,1,mutual)
        joint_limit = {k:(LIMIT-70-(3*watts[k] if k=='U4' else 5*other))/watts[k]-JC[k] for k in JC}
        case_limit = {k:LIMIT-JC[k]*p for k,p in watts.items()}
        self_limit = {k:(LIMIT-70-(JC[k]+1)*p)/(p if k=='U4' else other) for k,p in watts.items()}
        mutual_limit = {k:(LIMIT-trials['70C_3_5_0'][k])/(other if k=='U4' else watts['U4']) for k in JC}
        rows.append(dict(deck=deck,tolerance=tol,watts=watts,secondary_W=other,
                         prior_70C_restricted_U4_C=prior_combined,temperatures_C=trials,
                         max_joint_K_W=joint_limit,max_case_C=case_limit,
                         max_self_K_W=self_limit,max_transfer_K_W=mutual_limit))
    return dict(input_observations=len(inputs),distinct_electrical_tolerance_cases=len(rows),
                thermal_limit_C=LIMIT,rows=rows)


if __name__=='__main__':
    result=run()
    (MODULE/'results/split-regulator-sinks.json').write_text(json.dumps(result,indent=1)+'\n')
    for key in result['rows'][0]['temperatures_C']:
        print(key, {k:round(max(r['temperatures_C'][key][k] for r in result['rows']),3) for k in JC})
