"""Build revision B power decks from the immutable cold-start model."""
from hashlib import sha256
from pathlib import Path
import sys
import json

REV = Path(__file__).resolve().parents[1]
WHOLE = REV.parent
SIM = WHOLE / 'simulation'
OUT = REV / 'evidence'
sys.path.insert(0, str(WHOLE / 'tools'))
import check_preamp_start_pass as legacy
import check_parallel_reservoir_start as bank
from check_ht_precharge import sp

DATA = json.loads(bank.REFERENCE.read_text())
LINES = (108, 120, 132, 198, 220, 235.4, 242)
NODES = ('main', 'screen', 'screenreg', 'screenmon', 'pre', 'early')


def source_row(line, corner=-1, heater=1., phase=0):
    source = 242 if line == 235.4 else line
    rows = [x for x in DATA['rows'] if x['mains_V'] == source
            and x['phase_deg'] == phase and x['heater_resistance_fraction'] == heater
            and x['paired_corner'] == corner]
    assert len(rows) == 1, (line, corner, heater, phase)
    return dict(rows[0], mains_V=line)


def replace_card(deck, ref, *cards):
    items = [l for l in deck.splitlines() if l.split(' ', 1)[0] == ref]
    if len(items) != 1:
        raise ValueError((ref, len(items)))
    return deck.replace(items[0]+'\n', ''.join(line+'\n' for line in cards), 1)


def clamp(deck, breakdown, bypass='', extra=''):
    """Back up each floating reference with a separate shunt. Do not clamp the output to ground."""
    protect = [f'.model ZREF D(BV={breakdown} IBV=5m RS=10 IS=1p N=2 CJO=30p)']
    for suffix in ('1', '2'):
        if suffix != bypass and breakdown:
            pin = 'GREF' if suffix == '1' else 'GREF2'
            protect.extend([f'VZA{suffix} {pin} ZK{suffix} 0', f'DZA{suffix} OUT ZK{suffix} ZREF'])
    if not breakdown:
        protect = []
    assert deck.count('.ends PREPASS') == 1
    return deck.replace('.ends PREPASS', '\n'.join([*protect, extra, '.ends PREPASS']))


def reference_loads(deck):
    deck = replace_card(deck, 'R506', 'RHUP pre href 33.3333333333k')
    deck = replace_card(deck, 'R507', 'RHDN href 0 33.3333333333k')
    deck = replace_card(deck, 'Cupref')
    deck = replace_card(deck, 'C505')
    # Model both independent, intact sense strings at every storage node.
    loads = ['Vpedestal ref165 0 1.65']
    for key in NODES:
        for suffix in 'AB':
            loads.append(f'Rmon_{key}_{suffix} {key} ref165 12.02meg')
    return deck.replace('.end\n', '\n'.join([*loads,'.end','']), 1)


def pass_stage(deck, r=646, vt=(-2.5,-4.5), delay=0, lane='both',
               parasitic=1., knee=25.4, bypass='', extra=''):
    deck = legacy.install(deck, r, vt, delay, parasitic, lane)
    return clamp(deck, knee, bypass, extra)
