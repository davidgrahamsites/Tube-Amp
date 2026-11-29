"""Compare the real two-position winding connector route and the alternative U4 feed pair."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

from reservoir_delivery import RESULTS, rectifier_jobs
from routed_bank_feed import NETWORK, port_budget
from trench_bridge_feed import test

# Characteristic U, 5.6 + 3.3 ohm. Add a 120 K element excursion and
# both per-part constants in the 2000-hour test allowance to initial tolerance.
PAIR = (5.6, 3.3)
PART_TOL = .01
TEMP_TOL = 50e-6 * 120
LIFE_TOL = .005 + .1/sum(PAIR)
TOL = (1+PART_TOL) * (1+TEMP_TOL) * (1+LIFE_TOL) - 1


def simulate(args):
    job, winding, wire, delivered, arms, common = args
    return test((job, winding, wire, delivered), bridge_arms=arms, charge_common=common,
                feed_options=[(8.6, .04), (8.9, TOL)])


SCENARIOS = ('ideal_heat', 'jst_nominal_foil', 'jst_thin_foil', 'aged_jst_thin_foil')


def main(names=SCENARIOS, output=RESULTS/'winding-connector-feed.json'):
    native = json.loads(NETWORK.read_bytes())
    candidate = json.loads((RESULTS/'winding-connector-geometry.json').read_bytes())
    scenarios = []
    with ProcessPoolExecutor(max_workers=3) as workers:
        for name in names:
            heat = name == 'ideal_heat'
            foil = 55 if name.endswith('thin_foil') else 70
            group = next(v for v in native['scenarios'] if v['foil_um']==foil and v['copper_C']==100)
            arms, common, load = port_budget(group['nets'], max)
            if heat:
                for refs in arms:
                    for key in refs: refs[key] = 0.
                winding, wire, lead = 25, .00001, .00001
                load, common = [0.]*3, [0.]*2
            else:
                winding, wire, lead = 75, .010, .015
                # Entire branch current traverses one added winding conductor.
                # Scale the measured trial length for thin finished copper.
                # Allocate an extra 1 mOhm per layer transition/contact to copper,
                # in addition to the wire/contact budget and existing AC branches.
                for key, net in [('RA', 'CTRL_AC1'), ('RB', 'CTRL_AC2')]:
                    arms[0][key] += candidate[net]['R_mohm_100C'] * .001 * 70/foil + .001
                    if name.startswith('aged_'):
                        # Replace the 10 mOhm whole-branch estimate with the 20 mOhm
                        # conditioned contact maximum plus a 5 mOhm cable allowance.
                        arms[0][key] += .015
            delivery = tuple(x+lead for x in load)
            rows = list(workers.map(simulate, [(job,winding,wire,delivery,arms,common) for job in rectifier_jobs()]))
            feeds = {}
            for key in ('8.6','8.9'):
                items = [row['feed_trials'][key] for row in rows]
                feeds[key] = dict(U4_min_V=min(v['U4_min_V'] for v in items),
                                  regulator_max_C={ref:max(v['junction_C'][ref] for v in items)
                                                   for ref in ('U4','U5','U6','U7')},
                                  feed_pair_max_W=max(v['feed_pair_max_W'] for v in items))
            scenarios.append(dict(name=name, winding_C=winding, ac_and_diode_ohm=arms, charge_common_ohm=common,
                                  delivered_ohm=delivery, raw_min_V=min(v['board_positive_min_V'] for v in rows),
                                  neg_min_magnitude_V=min(v['board_negative_min_V'] for v in rows),
                                  feed=feeds, deck_sha256=[v['deck_sha256'] for v in rows]))
            print(name, feeds, flush=True)
    report = dict(checkpoint='CB-143', previous_board_sha256=native['pcb_sha256'],
                  scratch_geometry_sha256=sha256((RESULTS/'winding-connector-geometry.json').read_bytes()).hexdigest(),
                  candidate_MPNs=['RS02B5R600FE12','RS02B3R300FE70'], installed_tolerance=TOL,
                  source='https://www.vishay.com/docs/30204/rsns.pdf',
                  scope='Dual-anode curve on single-anode copper. Additional winding copper in the connector scratch board. Assumed connector and wire budget. Fixed-current steady load and two-sink cooling model. No plug pulse-temperature or transient resistor short qualification.',
                  scenarios=scenarios)
    output.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
