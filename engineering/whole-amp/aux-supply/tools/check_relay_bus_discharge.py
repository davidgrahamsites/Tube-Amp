"""Measure relay LED current after loss and bound the shared discharge load."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from dual_relay_load import regulator_control
from relay_local_clamp import MODULE, port_detector, run_case


def headroom(feed, bus_bleed, tolerance):
    """Both drivers commanded at 16 V, with 20 ohms in each common switch."""
    programmed = 1.3 / (110 * (1 - tolerance)) + .000105
    local = 10000 * (1 - tolerance)
    feed_high = feed * (1 + tolerance)
    bus_conductance = 1 / (bus_bleed * (1 - tolerance)) if bus_bleed else 0
    # Each driver draws programmed current plus its input bleed current.
    bus = (16 - 20 * .006 - 80 * programmed * local / (local + feed_high)) / (
        1 + 80 / (local + feed_high) + 40 * bus_conductance)
    input_v = local * (bus - feed_high * programmed) / (local + feed_high)
    at_limit = programmed + 10.2 / local
    required_bus = 10.2 + feed_high * at_limit
    minimum_bleed = 40 * required_bus / (16 - required_bus - 20 * (4 * at_limit + .006))
    return dict(feed_ohm=feed, bus_bleed_ohm=bus_bleed, tolerance=tolerance,
                minimum_actual_bleed_ohm=minimum_bleed, headroom_V=input_v - 5.2,
                shorted_input_feed_W=26.92**2 / (feed * (1 - tolerance)))


def transient(case):
    model, raw, temp, event, resistance, capacitance, feed, switched = case

    def fixture(deck, tests):
        for name in ('main', 'bypass'):
            cap = f'Cin{name} in{name} 0 100n Rser=.1'
            resistor = f'Rfeed{name} post in{name} 330'
            if deck.count(cap) != 1 or deck.count(resistor) != 1:
                raise ValueError('Local driver circuit changed')
            deck = deck.replace(cap, f'Cin{name} in{name} 0 {capacitance}n Rser=.1')
            deck = deck.replace(resistor, f'Rfeed{name} post in{name} {feed}')
        if switched:
            # Sensitivity only. Approximate added gate charge with 2 nF and reuse
            # the existing 3.5 V, 10 ohm switch. This is not a vendor MOSFET model.
            deck += f'Rbus post drain {resistance}\nSdrain drain 0 gate 0 sink\nCextra gate 0 2n\n'
        elif resistance:
            deck += f'Rbus post 0 {resistance}\n'
        extra = {'post_before': 'AVG V(post) FROM=1.5m TO=1.9m',
                 'post_at_1ms': 'FIND V(post) AT=2.999m'}
        for key, expression in extra.items():
            deck += f'.meas tran {key} {expression}\n'
        return deck, {**tests, **extra}

    row = run_case((model, raw, temp, event, False, 1000, 30), max_step_us=.25,
                   continuous_fault=event.startswith('short at'), fixture=fixture)
    return dict(bus_bleed_ohm=resistance, input_cap_nF=capacitance,
                feed_ohm=feed, switched=switched, **row)


def run(detector, regulator):
    with TemporaryDirectory() as directory:
        model = port_detector(detector, Path(directory))
        baseline = product([model], (16, 26.92), (25, 70), ['short at 1'],
                           (0, 1500, 2200, 3300), (100, 120), [330], [False])
        events = ('short at 0', 'short at 0.1', 'short at 1', 'short at 3',
                  'on before loss', 'fresh command', 'startup')
        switched = product([model], (16, 26.92), (25, 70), events, [1530], [120], [330], [True])
        # Independent endpoints: a stronger feed may recharge the bus before loss,
        # while a weaker feed slows discharge from each capacitor afterwards.
        alternative = product([model], (16, 26.92), (25, 70), ['short at 1'],
                              [1836], [120], [316 * .98, 316 * 1.02], [False])
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(transient, [*baseline, *switched, *alternative]))
            controls = [regulator_control(regulator, 330, 16, (3.6, 3.6), bus_bleed=r)
                        for r in (0, 1500, 2200, 3300)]
    return dict(checkpoint='CB-208', rows=rows, dc_controls=controls,
                bounds=[headroom(f, r, t) for f, r, t in product(
                    (330, 316), (0, 1500, 1800, 2200, 3300), (.01, .02))],
                hardware_verified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('detector', type=Path)
    parser.add_argument('regulator', type=Path)
    args = parser.parse_args()
    result = run(args.detector.resolve(), args.regulator.resolve())
    (MODULE / 'results/relay-bus-discharge.json').write_text(json.dumps(result, indent=1) + '\n')
