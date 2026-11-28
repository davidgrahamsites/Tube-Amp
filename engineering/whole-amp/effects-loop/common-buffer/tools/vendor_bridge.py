"""CB-021. Import the Diodes US1G card and include both charger isolation capacitances."""
from contextlib import contextmanager
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import multiprocessing
import re
import sys
from unittest.mock import patch

import fixed_gain as gain
import live_bias_short
import qualify_dual_bridge
from dual_bridge import dual_bridge
from sic_shunt import MODEL_SHA

DIODE_SHA = '18a58e53f53348a8c5a106d6441a658860700617c23583f0567a5e01a50b8d33'
DIODE_SOURCE = 'https://www.diodes.com/spice/download/722/US1G.spice.txt'


@contextmanager
def vendor_pair(diode_file, terminal_pf, charger_pf, *args, **settings):
    raw = Path(diode_file).read_bytes()
    if sha256(raw).hexdigest() != DIODE_SHA:
        raise ValueError('US1G model hash differs from the checked source')
    card = re.search(r'^\.MODEL DI_US1G (D\s*\([^)]*\))', raw.decode(), re.I | re.M)[1]
    card = ' '.join(re.sub(r'\s*\n\+\s*', ' ', card).split())
    original = gain._load

    def insert(deck):
        deck, count = re.subn(r'(?im)^(\.model bridge18[ab](?:B20)?) D\([^\n]*\)$',
                              lambda m: m[1] + ' ' + card, deck)
        if count != 4:
            raise ValueError(f'Expected four diode model aliases, found {count}')
        original(deck)

    with patch.object(gain, '_load', insert), dual_bridge(*args, terminal_pF=terminal_pf,
                                                          charger_pF=charger_pf, **settings):
        yield


def run(spec):
    sic, diode, cap, charger, kind, arguments = spec
    module = live_bias_short if kind == 'charged' else qualify_dual_bridge

    def pair(*args, **settings):
        return vendor_pair(diode, cap, charger, *args, **settings)

    with patch.object(module, 'dual_bridge', pair):
        row = module.case((sic, *arguments))
    # Legacy fixture records proxy diode data. The imported card supersedes it.
    for key in ('Cjo_pF', 'transit_ns', 'ratio'):
        row.pop(key, None)
    return dict(row, terminal_pF=cap, charger_pF=charger, fixture=kind)


def cases(sic, diode):
    for cap, charger in product((270, 390), ((50, 50), (5, 5))):
        for a, b in ((2, 2), (0, 2), (2, 0)):
            for v in (-160, 0, 160):
                yield sic, diode, cap, charger, 'static', ('quiet', v, None, a, b, None, 0, False)
        for v, hot in product((.135, 4.27, 13.5, 22, 42.7, 85, 135), (False, True)):
            yield sic, diode, cap, charger, 'audio', ('tone', v, hot, 2, 2, None, 0, False)
    for a, b, late in ((0, 1.5, 'B'), (1.5, 0, 'A'), (0, 0, None)):
        for phase, sign in product((0, 90, 180, 270), (-1, 1)):
            yield sic, diode, 390, (50, 50), 'static', ('playing', phase, sign, a, b, late, 20 if late else 0, False)
    for ch, sign, k in product('AB', (-1, 1), (-.25, 0, .25)):
        yield sic, diode, 390, (50, 50), 'charged', (ch, 'quiet', sign, None, 30, k, 1)
    for sign, phase in product((-1, 1), (90, 270)):
        yield sic, diode, 390, (50, 50), 'charged', ('A', 'playing', sign, phase, 30, -.25, 1)


if __name__ == '__main__':
    with multiprocessing.get_context('spawn').Pool(5, maxtasksperchild=1) as pool:
        rows = pool.map(run, cases(*sys.argv[1:3]), chunksize=1)
    out = dict(diode_url=DIODE_SOURCE, diode_sha256=DIODE_SHA, sic_sha256=MODEL_SHA, rows=rows)
    (gain.MODULE/'results/vendor-bridge.json').write_text(json.dumps(out, indent=1, default=float)+'\n')
