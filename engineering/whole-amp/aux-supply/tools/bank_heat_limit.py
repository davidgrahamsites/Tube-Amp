"""Heat sensitivity with negligible wiring loss and an ideal PCB conductor."""
from concurrent.futures import ProcessPoolExecutor
import json
from reservoir_delivery import RESULTS, rectifier_jobs
from routed_bank_feed import run


def main():
    arms = ({ref: 0. for ref in ('RA', 'RB')}, {f'D{i}': 0. for i in range(201, 205)})
    lead = .00001
    with ProcessPoolExecutor(max_workers=3) as workers:
        rows = list(workers.map(run, [(job, 25, lead, (lead,)*3, arms, (0., 0.)) for job in rectifier_jobs()]))
    feed = [r['feed_trials']['8.6'] for r in rows]
    highest = max(r['junction_C']['U4'] for r in feed)
    report = dict(checkpoint='CB-142', winding_C=25, ohm_per_external_path=lead, pcb_ohm=0,
                  scope='Heat sensitivity for ideal bus bars and 10 microohm wiring. 100 VA trial, 8.6 ohm feed. Both physical tab legs may share current. Delivered ground moves with load imbalance. Cooling coefficients and forward-drop curve remain imposed.',
                  U4_max_C=highest, hottest_regulator_C=max(max(r['junction_C'].values()) for r in feed),
                  rows=rows)
    (RESULTS/'bank-heat-limit.json').write_text(json.dumps(report, indent=2)+'\n')
    print(highest)


if __name__ == '__main__':
    main()
