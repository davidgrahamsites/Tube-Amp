"""Check working voltage and heat at the original R618 during repeated rail faults."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json

from check_mixer_capacitor_fault import EDGE, SIM, run


def replay(job, finer=False):
    coupler, direction, hz, duty, grid, corner = job
    cycles = 10
    step = min(4e-6, 1/(120*hz))/(2 if finer else 1)
    case = (350., direction, 'opposed_reversal', coupler, 'open', corner, grid)
    return run(case, step=step, end=EDGE+cycles/hz, periodic=(hz,duty,cycles))


def main():
    steps = json.loads((SIM/'mixer-capacitor-fault.json').read_text())
    assert len(steps['rows']) == 432
    # Two initial charge directions. Exercise the three capacitor states across
    # the interaction band of the receiver coils, then check actual grid loads.
    jobs = list(product(('intact','one_short','both_short'), (-1,1),
                        (20.,1000.,10000.,20000.,32000.,48000.,75000.),
                        (.1,.5,.9), ('disconnected',), (1,)))
    jobs.extend(product(('intact','one_short','both_short'),(-1,1),(20000.,32000.),
                        (.1,.5,.9),('light_grid','connected'),(-1,1)))
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(replay,jobs))
    worst=max(range(len(rows)),key=lambda i:rows[i]['maximum_cycle_RMS_V'])
    fine=replay(jobs[worst],True)
    error=abs(fine['maximum_cycle_RMS_V']-rows[worst]['maximum_cycle_RMS_V'])
    assert error<.5
    heat=max(r['maximum_cycle_mean_W'] for r in [*rows,fine])
    original_power=.6*(155-85)/(155-70)
    result=dict(checkpoint='CB-336',hardware_verified=False,mpn='MF0207FTE52-1M',
                working_V_DC_or_RMS=350.,maximum_overload_V=700.,short_overload_test_s=5.,
                allowed_W_at_85C=original_power,coarse_case_count=len(jobs),rows=rows,
                worst_coarse=rows[worst],refined=fine,max_refinement_difference_V=error,
                maximum_cycle_mean_W=heat,peak_isolated_V=max(r['refined']['R618_peak_V']
                    for r in steps['timing_and_refinements']),
                sources=['https://www.yageogroup.com/component-documentation/download/specsheet/MF0207FTE52-1M'],
                scope='Ten consecutive cycles after each initial DC solution. The PA is forced across its entire '
                      '0 to 350 V supply and the wet buffer reverses between -20 and +20 V. Includes 10%, 50% '
                      'and 90% duty. A maximum one-cycle RMS is deliberately compared to a continuous rating. '
                      'The 5 s overload specification is a component test, not an arbitrary pulse-train rating.')
    (SIM/'mixer-working-voltage.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
