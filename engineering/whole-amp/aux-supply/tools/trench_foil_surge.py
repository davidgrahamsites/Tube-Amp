"""Switch the candidate dual-anode bridge on at high line with cold copper."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json

from bank_start_surge import calculate
from reservoir_delivery import RESULTS
from routed_bank_feed import port_budget
from trench_bridge_feed import CURVES


def start(args, *, report_primary=False):
    mode,phase,winding_c,metal,step=args
    group=json.loads((RESULTS/'trench-foil-network.json').read_text())['nominal_foil']
    groups={}
    for name,g in group['nets'].items():
        options=list(g['lead_cases'].values())
        groups[name]=dict(ends=options[0]['ends'],leg_trials=[r for op in options for r in op['leg_trials']])
    (ac,diodes),common,_=port_budget(groups,min)
    ratio=(1+.00393*(winding_c-20))/(1+.00393*80) if metal else 0.
    for arms in (ac,diodes):
        for key in arms:arms[key]=max(0.,arms[key])*ratio
    common=[max(0.,x)*ratio for x in common]
    row=calculate((1,mode,.75,phase,.001,.001 if metal else .00001,step),bridge_arms=(ac,diodes),
                  charge_common=common,winding_scale=1+.00393*(winding_c-25),
                  forward_points=CURVES['light_drop_sensitivity'],report_primary=report_primary)
    return dict(row,winding_C=winding_c, include_foil=metal)


def main():
    cases=list(product(((132,115,60),(242,230,50)),range(0,181,15),(0,25),(False,True),(2e-6,)))
    with ProcessPoolExecutor(max_workers=3) as workers:
        rows=list(workers.map(start,cases))
    index=max(range(len(rows)),key=lambda i:rows[i]['peak_diode_A'])
    fine=start((*cases[index][:-1],1e-6))
    report=dict(checkpoint='CB-144',source='https://www.st.com/resource/en/datasheet/stpst10h100sb.pdf',
                cases=rows,refined=fine, max_10ms_A2s=max(r['max_10ms_A2s'] for r in [*rows,fine]),
                scope='100 VA, +20% bank capacitance, 1 mOhm ESR. Physical board uses a componentwise low DC resistance from the landed metal. The lossless foil case uses 10 microohm external paths. Low forward drop and 0 °C winding independently stress turn-on. Excludes transformer inductance, core hysteresis, contact bounce, upstream fuse and repeated hot starts.')
    (RESULTS/'trench-foil-surge.json').write_text(json.dumps(report,indent=2)+'\n')
    print(fine['peak_diode_A'],report['max_10ms_A2s'])


if __name__=='__main__':
    main()
