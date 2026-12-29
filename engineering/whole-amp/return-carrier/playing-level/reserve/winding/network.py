"""Two-port winding substitution and loaded AC checks for the T05-K return."""
from pathlib import Path
import os
import sys

for key in ('OPENBLAS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[key] = '1'
ROOT = Path(__file__).resolve().parent
LEVEL = ROOT.parents[1]
old = sys.path[:]
try:
    sys.path.insert(0, str(LEVEL))
    import loaded as k
finally:
    sys.path[:] = old
assert Path(k.__file__) == LEVEL / 'loaded.py'
np = k.np
BASE = 15.8113883008419
TRIAL = 14.624
OLD = 780.
NEW = 779.4
CARDS = ('Eturns induced 0 ex fn ', 'Fload ex fn Vsense ')
AUDIO = LEVEL / 'evidence/original.json'
TAP = {'heavier':'H', 'lighter':'L'}
PULSES = {case: LEVEL / f'recovery/evidence/780{letter}-5.json' for case, letter in TAP.items()}


def pair(deck, ratio):
    """Keep the reflected current and forward voltage on the same ratio."""
    assert ratio in (BASE, TRIAL) and deck.count('Vsense induced winding 0\n') == 1
    for card in CARDS:
        previous = card + str(BASE) + '\n'
        assert deck.count(previous) == 1
        deck = deck.replace(previous, card + str(ratio) + '\n')
    return deck


def net(data, case, bank, ratio, trim, stage):
    raw = k.fixture(data, case, stage, trim, bank=(1198., bank))
    return pair(k.variant(raw, 12500, 'active'), ratio)


def set_wiper(data, case, bank, ratio):
    """Repeat loaded.calibrate with the replacement applied before every fit."""
    trim = 2091.
    for _ in range(4):
        deck = net(data, case, bank, ratio, trim, 'fit')
        sig, _ = k.sweep(deck, True)
        v = float(abs(sig['fx_return'][0]) * .1 / np.sqrt(2))
        if abs(v - k.TARGET) < .00001:
            assert 110.6 < trim < 4359.4
            return trim
        trim = k.RF / ((1 + k.RF/(k.RG+trim))*k.TARGET/v - 1) - k.RG
    raise AssertionError((trim, v))


def trace(data, ref, case, bank, ratio, trim, stage):
    d = net(data, case, bank, ratio, trim, stage)
    wave, _ = k.sweep(d)
    gain = wave['fx_return']/wave['tip']
    db = 20*np.log10(abs(gain/ref))
    pick = np.searchsorted(k.GRID, k.POINTS)
    audio = (k.GRID >= 80) & (k.GRID <= 5000)
    worst = int(np.argmax(abs(db)*audio))
    v = abs(wave['fx_return'])
    return dict(deck=k.fingerprint(d), JR1_1k_Vrms=float(v[pick[1]]*.1/np.sqrt(2)),
                JR1_20k_per_source_V=float(v[pick[-1]]),
                delta_from_PA340_dB=db[pick].tolist(),
                worst_audio_dB=float(db[worst]), worst_audio_Hz=int(k.GRID[worst]))


def scan():
    data = k.board()
    prior = k.read(AUDIO)
    assert np.array_equal(prior['Hz'], k.GRID)
    assert all(k.sha(k.WHOLE/f) == digest for f, digest in prior['files'].items())
    control, = [r for r in prior['rows'] if r['state']=='active' and r['presence_ohm']==12500]
    ref = np.array(control['ratio'][0]) + 1j*np.array(control['ratio'][1])
    rows = []
    for case in TAP:
        pulse = k.read(PULSES[case])
        assert pulse['cycles'] == list(range(14, 19)) and pulse['case'] == case
        assert pulse['step_ns'] == 5 and pulse['passed']
        for bank in (OLD, NEW):
            original = set_wiper(data, case, bank, BASE)
            reset = set_wiper(data, case, bank, TRIAL)
            for tag, n, trim in [('reference',BASE,original), ('unchanged',TRIAL,original),
                                 ('refitted',TRIAL,reset)]:
                fitted, held = [trace(data, ref, case, bank, n, trim, stage)
                                for stage in ('fit', 'held')]
                if tag == 'reference' and bank == OLD:
                    assert trim == pulse['trim_ohm']
                    baseline = held['JR1_20k_per_source_V']
                factor = held['JR1_20k_per_source_V']/baseline
                estimate = [x*factor for x in pulse['fund_Vpk']]
                lo, hi = k.LIMITS['20000']
                margin = min(min(estimate)-lo, hi-max(estimate))
                row = dict(case=case, Cg_pF=bank, n=n, mode=tag, trim_ohm=trim, fitted=fitted,
                           held=held, scale=factor, estimated_Vpk=estimate,
                           estimated_margin_V=margin)
                rows.append(row)
                print(case, bank, tag, 'trim', round(trim, 3), '1 kHz', round(fitted['JR1_1k_Vrms'], 6),
                      '20 kHz', round(held['JR1_20k_per_source_V'], 5), 'est.', round(estimate[-1], 5),
                      'margin', round(margin, 5), 'band dB', round(held['worst_audio_dB'], 5), flush=True)
    return rows
