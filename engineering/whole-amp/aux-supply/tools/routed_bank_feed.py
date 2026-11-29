"""Apply the resistance of the routed bank interface to the loaded supply model."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

from reservoir_delivery import RESULTS, rectifier_jobs
from trench_bridge_feed import test as simulate

NETWORK = RESULTS / 'bank-copper-network.json'
BOARD = RESULTS.parents[1] / 'three-board-layout/boards/Renegade_PowerControl.kicad_pcb'


def port_budget(nets, envelope):
    winding = {}
    electrodes = {name: 0. for name in ('D201', 'D202', 'D203', 'D204')}
    common = []
    for net in ('CTRL_AC1', 'CTRL_AC2', 'BRIDGE_POS', 'BRIDGE_NEG'):
        group = nets[net]
        rows = group['leg_trials']
        shared = envelope(row['shared_ohm'] for row in rows)
        if net.startswith('CTRL_AC'):
            winding[{'CTRL_AC1': 'RA', 'CTRL_AC2': 'RB'}[net]] = shared
        else:
            common.append(shared)
        for pin in group['ends']:
            ref = pin.split('.')[0]
            electrodes[ref] += envelope(row['diode_ohm'][pin] for row in rows)
    load = [envelope(row['terminal_ohm'][0][0] for row in nets[net]['leg_trials'])
            for net in ('CTRL_RAW', 'NEG_RAW', 'GND')]
    return (winding, electrodes), common, load


def run(args):
    job, winding_c, charge, delivery, arms, common = args
    return simulate((job, winding_c, charge, delivery), bridge_arms=arms, charge_common=common)


def main():
    network = json.loads(NETWORK.read_text())
    baseline = json.loads((BOARD.parents[1]/'review/bank-interface.json').read_bytes())
    assert network['pcb_sha256'] == baseline['pcb_sha256']
    rows = []
    cases = [(25, .001, .001, 70, 25, 25, min), (75, .010, .015, 70, 20, 100, max),
             (75, .010, .015, 55, 15, 100, max)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for winding, charge, lead, foil, plating, copper, envelope in cases:
            group = next(s for s in network['scenarios'] if
                         (s['foil_um'], s['barrel_um'], s['copper_C']) == (foil, plating, copper))
            arms, common, board_load = port_budget(group['nets'], envelope)
            delivered = tuple(lead + v for v in board_load)
            trials = list(pool.map(run, [(j, winding, charge, delivered, arms, common) for j in rectifier_jobs()]))
            feeds = [r['feed_trials']['8.6'] for r in trials]
            bounds = dict(positive_min_V=min(r['board_positive_min_V'] for r in trials),
                          negative_min_magnitude_V=min(r['board_negative_min_V'] for r in trials),
                          U4_min_V=min(f['U4_min_V'] for f in feeds),
                          U4_max_C=max(f['junction_C']['U4'] for f in feeds),
                          hottest_C=max(max(f['junction_C'].values()) for f in feeds),
                          feed_pair_max_W=max(f['feed_pair_max_W'] for f in feeds))
            rows.append(dict(winding_C=winding, external_charge_ohm=charge, external_delivery_ohm=lead,
                             copper_C=copper, foil_um=foil, plating_um=plating, envelope=envelope.__name__,
                             ac_and_electrode_ohm=arms, common_charge_ohm=common, pcb_delivery_ohm=board_load,
                             limits=bounds, trials=trials))
            print(winding, foil, bounds, flush=True)
    report = dict(checkpoint='CB-142', pcb_sha256=network['pcb_sha256'],
                  copper_sha256=sha256(NETWORK.read_bytes()).hexdigest(),
                  conditions='New diode electrical fit on old single-anode copper. Independent smaller branch values for maximum heating and larger values for voltage loss. Representative load terminals R801.1, U7.2 and U7.1. External path budgets exclude PCB copper. No added resistance or thermal credit for the prospective second anode, plug metallurgy or distributed ground. Feed and cooling sensitivities inherited from CB-141.',
                  scenarios=rows)
    (RESULTS / 'routed-bank-feed.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
