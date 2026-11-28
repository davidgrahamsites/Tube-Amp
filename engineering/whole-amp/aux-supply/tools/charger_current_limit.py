"""CB-029. Compare startup support for a current-limited secondary charger."""
from itertools import product
import json
import multiprocessing

from bridge_charger_load import evaluate, thermal


def cases():
    prior = json.loads((thermal.MODULE/'results/guard-transformer.json').read_text())
    for count, size, mode, regulation, line, heavy, charge, unit_esr in product(
            (1, 2), (0, 1), prior['modes'], (.75, 1.25), (.9, 1.1),
            (False, True), (0, .115), (.0581, .71)):
        nominal = 10000 * count
        # Cross both capacitance endpoints even at the same load/line corner.
        for fraction in (.8, 1.2):
            yield ('split', charge, size, nominal*fraction, mode, line, regulation,
                   prior['baseline']['profiles'][-1], heavy, nominal, unit_esr/count)


if __name__ == '__main__':
    with multiprocessing.get_context('spawn').Pool(4) as pool:
        rows = pool.map(evaluate, cases())
    result = dict(scope='Separate imposed charger current on each rail, maximum actuator profile, '
                  'one or two identical 10,000 uF cans per rail, equal sharing assumed. '
                  'Cold 0.71 ohm per can is a conservative 120 Hz impedance sensitivity. '
                  'Magnetizing inrush and the physical regulator are outside the fixture.', rows=rows)
    (thermal.MODULE/'results/charger-current-limit.json').write_text(json.dumps(result, indent=1)+'\n')
