"""Reflect the two auxiliary winding currents to the inlet over the first 100 ms."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json

from trench_foil_surge import RESULTS, start

if __name__=='__main__':
    jobs=list(product(((132,115,60),(242,230,50)),range(0,181,15),(0,25),(False,True),(2e-6,)))
    with ProcessPoolExecutor(max_workers=3) as pool:
        run=partial(start,report_primary=True)
        rows=list(pool.map(run,jobs))
        worst={max((i for i,r in enumerate(rows) if r['mains_V']==v),key=lambda i:rows[i][k])
               for v,k in product((132,242),('primary_capacitor_100ms_A2s','primary_capacitor_peak_A'))}
        fine=list(pool.map(run,[(*jobs[i][:-1],1e-6) for i in sorted(worst)]))
    for i,r in zip(sorted(worst),fine):
        assert abs(r['primary_capacitor_100ms_A2s']/rows[i]['primary_capacitor_100ms_A2s']-1)<.01
    error=max(r['peak_kcl_referred_error_A'] for r in rows+fine)
    assert error<.001,error
    (RESULTS/'aux-primary-surge.json').write_text(json.dumps(dict(checkpoint='CB-312',hardware_verified=False,
        scope='VPT30-3330 bank-charging component of inlet current; 56.4 mF per rail. Core excitation, auxiliary active loads and the control switchmode supply are separate.',
        steady_primary_V=[115,230],end_s=.100,refined_indices=sorted(worst),refined=fine,rows=rows),
        indent=1,allow_nan=False)+'\n')
