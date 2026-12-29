"""Read the saved CB-335 fault circuits and report voltage across the 1.37 megohm spring feed."""
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
AMP = ROOT / 'engineering/whole-amp'
sys.path.insert(0, str(AMP / 'tools'))
from check_mixer_capacitor_fault import run as original_fault
import spice_runtime as spice


CLAMP_KNEES = {'original_without_send_clamps': None, 'spring_powered': 15.5, 'spring_unpowered': 0.5}


class CircuitCaptured(Exception):
    """Stop the original fixture before simulation. Reuse the exact circuit it produced."""


def fault_deck(case, clamp):
    lines = []
    def capture(deck):
        lines.append(deck)
        raise CircuitCaptured()
    try:
        with patch.object(spice, 'load', capture):
            original_fault(case)
    except CircuitCaptured:
        pass
    deck, = lines
    assert 'R601 send send_in 1.37meg' in deck
    knee = CLAMP_KNEES[clamp]
    if knee is not None:
        model = f'Bspringclamp send_in 0 I=(max(0,V(send_in)-{knee})-max(0,-V(send_in)-{knee}))/1'
        deck = deck.replace('.options', model + '\n.options')
    return deck


def fault_reading(job):
    case, clamp, step, end = job
    spice.load(fault_deck(case, clamp))
    spice.cmd('save v(send) v(send_in) v(dry)')
    spice.cmd(f'tran {step} {end} 0 {step}')
    time = np.asarray(spice.vector('time'))
    assert time[-1] >= end - 1e-12
    feed, tap, dry = [np.asarray(spice.vector('v(' + net + ')')) for net in ('send', 'send_in', 'dry')]
    drop = feed - tap
    at_peak = int(np.argmax(abs(drop)))
    above = np.flatnonzero(abs(drop) > 350.)
    def upper_interval(first, last):
        return float(time[min(len(time)-1, last+1)] - time[max(0,first-1)])
    spans = []
    for _, group in groupby(enumerate(above), key=lambda item: item[1] - item[0]):
        indices = [index for _, index in group]
        spans.append(upper_interval(indices[0], indices[-1]))
    assert abs(drop[-1]) < 350, 'Extend the window until the last high-voltage excursion ends.'
    return dict(case=case, clamp=clamp, step_s=step, end_s=end, peak_s=float(time[at_peak]),
                dry_at_peak_V=float(dry[at_peak]), IN_AC_at_peak_V=float(feed[at_peak]),
                SEND_IN_at_peak_V=float(tap[at_peak]), peak_V=float(abs(drop[at_peak])),
                peak_W_nominal=float(drop[at_peak]**2 / 1.37e6), last_V=float(drop[-1]),
                energy_in_window_J=float(np.trapezoid(drop**2/1.37e6,time)),
                longest_contiguous_over_350V_upper_s=max(spans,default=0),
                first_to_last_over_350V_upper_s=upper_interval(above[0],above[-1]) if len(above) else 0)


def fault_screen():
    source = json.loads((AMP / 'simulation/mixer-capacitor-fault.json').read_bytes())
    fields = ('rail_V','direction','wet_mode','coupler','K3','corner','phase_inverter_grid')
    cases = [tuple(row[key] for key in fields) for row in source['rows']]
    jobs = [(case, clamp, .25e-6, .0005) for case in cases for clamp in CLAMP_KNEES]
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(fault_reading, jobs, chunksize=8))
    groups = []
    for rail in sorted({case[0] for case in cases}):
        for clamp in CLAMP_KNEES:
            matches = [r for r in rows if r['case'][0] == rail and r['clamp'] == clamp]
            criteria = ('peak_V', 'longest_contiguous_over_350V_upper_s','first_to_last_over_350V_upper_s')
            extreme = {k:max(matches, key=lambda r:r[k]) for k in criteria}
            fine = {}
            for case in {tuple(row['case']) for row in extreme.values()}:
                fine[case] = fault_reading((case,clamp,.0625e-6,.003))
            groups.append(dict(rail_V=rail, clamp=clamp, cases=len(matches),
                               maxima_coarse={k:r[k] for k,r in extreme.items()},
                               refined_by_criterion={k:fine[tuple(r['case'])] for k,r in extreme.items()},
                               decay_peak_case=fault_reading((extreme['peak_V']['case'],clamp,5e-6,.5))))
    return dict(cases=len(rows), original_cases=len(cases), case_order=fields, groups=groups)


def normal_screen():
    from hashlib import sha256
    module = AMP / 'effects-loop/common-buffer'
    sys.path.insert(0, str(module/'tools'))
    from apex_return import deck, sp
    source = json.loads((module/'results/apex-return.json').read_bytes())
    rows = []
    for key, receipt in source.items():
        if not key.startswith('guard-'):
            continue
        a = receipt['parameters']
        net = deck(a['hz'],a['peak'],a['pf'],a['rail'],a['iso'],a['cc'],a['short'],a['temp'],
                   a['old_send'],a['part'],a['trimmed'],a['guarded'])
        assert sha256(net.encode()).hexdigest() == receipt['deck_sha256']
        sp.load(net)
        sp.cmd('op')
        sp.cmd('save v(in_ac) v(send_in)')
        hz = a['hz']
        stop = a['cycles']/hz
        step = 1/(hz*a['steps'])
        sp.cmd(f'tran {step} {stop} 0 {step}')
        t = np.array(sp.vector('time'))
        assert t[-1] >= stop-1e-12
        drop = np.array(sp.vector('v(in_ac)'))-np.array(sp.vector('v(send_in)'))
        window = t >= stop-2/hz
        rms = np.sqrt(np.trapezoid(drop[window]**2,t[window])/(t[window][-1]-t[window][0]))
        rows.append(dict(key=key, Hz=hz, temp_C=a['temp'], peak_V=float(max(abs(drop[window]))),
                         rms_V=float(rms), file_deck_sha256=receipt['deck_sha256']))
    return rows


if __name__ == '__main__':
    print(json.dumps(dict(faults=fault_screen(), program=normal_screen()), indent=2, allow_nan=False))
