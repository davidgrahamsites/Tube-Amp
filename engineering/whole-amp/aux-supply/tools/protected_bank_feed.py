"""Apply positive-only eFuse operating current and series loss to the 5+2 reservoir trial."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

from reservoir_delivery import RESULTS, rectifier_jobs
from trench_bridge_feed import test
from trench_foil_feed import envelope

# Two wirewound resistors with characteristic U, 1% initial tolerance,
# 120 K excursion and 2000-hour drift allocation (0.05 ohm per part).
PAIRS = ((5.1, 3.6), (4.7, 3.9), (5.1, 3.3))
FEEDS = [(round(sum(pair), 2), 1.01 * 1.006 * (1.005 + .1 / sum(pair)) - 1) for pair in PAIRS]


def run_case(args):
    job, temperature, external, delivery, arms, common, iq, series = args
    return test((job, temperature, external, delivery), bridge_arms=arms, charge_common=common,
                feed_options=FEEDS, positive_raw_iq_A=iq, series_loss_ohm=series)


def main():
    mesh_file = RESULTS / 'repacked-bank-copper.json'
    mesh = json.loads(mesh_file.read_bytes())
    arms, common, loads = envelope(mesh)
    scenarios = []
    jobs = rectifier_jobs()
    with ProcessPoolExecutor(max_workers=3) as pool:
        for condition, series in [('high_resistance', .053), ('high_resistance', .1), ('near_zero_heat', 0.)]:
            if condition == 'high_resistance':
                temperature, external, iq = 75, .025, .0017
                copper, shared = arms, common
                delivery = tuple(external + r for r in loads)
            else:
                temperature, external, iq = 25, .00001, 0.
                copper = tuple({key: 0. for key in group} for group in arms)
                shared = (0., 0.)
                delivery = (external,) * 3
            rows = list(pool.map(run_case, [(job, temperature, external, delivery, copper, shared, iq, series)
                                             for job in jobs]))
            limits = {}
            for value, tolerance in FEEDS:
                feeds = [r['feed_trials'][str(value)] for r in rows]
                limits[str(value)] = dict(installed_tolerance=tolerance,
                                          floor_V=min(f['U4_min_V'] for f in feeds),
                                          hottest_U4_C=max(f['junction_C']['U4'] for f in feeds))
            scenarios.append(dict(condition=condition, winding_C=temperature, external_branch_ohm=external,
                                  positive_controller_load_A=iq, controller_series_ohm=series, feeds=limits,
                                  deck_sha256=[r['deck_sha256'] for r in rows]))
            print(condition, series, limits, flush=True)
    report = dict(checkpoint='CB-146', source_mesh_sha256=sha256(mesh_file.read_bytes()).hexdigest(),
                  component_trial='TI TPS26630 in current-limiting latch-off mode. Normal feed load is below the datasheet on-resistance test range. 53 and 100 mOhm are imposed sensitivities. Upper heat screen credits no controller loss. Steady source model only.',
                  sources=['https://www.ti.com/lit/ds/symlink/tps2663.pdf','https://www.vishay.com/docs/30204/rsns.pdf'],
                  ohm_pairs=PAIRS, scenarios=scenarios)
    (RESULTS/'protected-bank-feed.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__=='__main__':
    main()
