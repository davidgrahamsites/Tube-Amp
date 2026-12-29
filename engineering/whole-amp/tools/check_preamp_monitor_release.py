"""CB-360. Check powered release of the original, loaded preamp monitor."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np

from check_preamp_monitor_ready import HD, SIM, loaded_monitor_deck, reset

END = .004
RELEASE = .0015
RAMP_END = .0017
EDGE = 1e-6
STEP = 1e-6
FINE = .25e-6
OUTPUTS = ('CMP', 'HOLD')
INPUTS = ('POS', 'SEN', 'FB', 'HALF')
READOUT = ('MON', 'VR', *OUTPUTS)
MODEL = HD / 'sources/LM2903B.lib'


def fixture(raw, pre, clamps, late, method, initial):
    deck, _ = loaded_monitor_deck(raw, 28350 if raw < 400 else 25650)
    old_source = 'VOUT OUT 0 PWL(0 0 .1 280 .2 280 .201 330 .3 330 .5 0 .65 0)'
    old_ref = 'min(2.5,max(0,V(MON)-.2))'
    assert deck.count(old_source) == deck.count(old_ref) == 1
    deck = deck.replace(old_source, f'VOUT OUT 0 {pre:.9g}')
    deck = deck.replace(old_ref, 'min(V(refcmd),max(0,V(MON)-.2))')
    reference = 'PWL(0 0 .0015 0 .0017 2.5)' if late else '2.5'
    lines = [f'Vset refcmd 0 {reference}', '.model testclamp SW(Ron=10 Roff=1T Vt=.5 Vh=.05)']
    for node, when in zip(('cmp', 'hold'), clamps, strict=True):
        command = '0' if when is None else '1'
        if when is not None and when < END:
            command = f'PWL(0 1 {when} 1 {when+EDGE} 0)'
        lines.extend([f'Vcl_{node} cl_{node} 0 {command}',
                      f'Scl_{node} {node} 0 cl_{node} 0 testclamp',
                      f'Cwire_{node} {node} 0 200p'])
    if initial:
        # Only the 1 uF MON capacitor starts charged. Solve all other nodes;
        # ngspice removes this constraint for the transient (no UIC).
        lines.append(f'.{initial} v(mon)=8.192')
    if method == 'gear':
        lines.append('.options method=gear maxord=2')
    return deck.replace('\n.end\n', '\n' + '\n'.join(lines) + '\n.end\n')


def simulate(raw, pre, clamps, late, step, method='gear', initial='ic', preserve=False):
    deck = fixture(raw, pre, clamps, late, method, initial)
    names = {key: f'v({key.lower()})' for key in (*READOUT, *INPUTS, 'CL_CMP', 'CL_HOLD', 'REFCMD')}
    names['LED_A'] = 'i(vled)'
    sp = reset.sp
    sp.logs.clear()
    sp.cmd('set ngbehavior=psa')
    sp.load(deck)
    sp.cmd('save ' + ' '.join(names.values()))
    command = f'tran {step} {END} 0 {step}'
    sp.cmd(command)
    log = list(sp.logs)
    t = np.asarray(sp.vector('time'))
    x = {key: np.asarray(sp.vector(name)) for key, name in names.items()}
    sp.cmd('destroy all')
    assert t.size > 1 and all(a.shape == t.shape and np.isfinite(a).all() for a in [t, *x.values()])
    assert t[0] == 0 and np.all(np.diff(t) > 0)
    if preserve:
        (SIM / 'preamp-monitor-release-interrupted.cir').write_text(deck)
        (SIM / 'preamp-monitor-release-interrupted.log').write_text('\n'.join(log) + '\n')
    pins = np.stack([x[k] for k in INPUTS])
    upper_margin = float(np.min(x['MON'] - 2 - pins))
    # Use the more conservative component limits from TI SLCS005AH section 5.6.
    # The model's invalid-range mid-supply drive is artificial.
    pin_min = float(pins.min())
    supply = [float(x['MON'].min()), float(x['MON'].max())]
    row = dict(raw_V=raw, each_feed_ohm=28350 if raw < 400 else 25650, pre_V=pre,
               cmp_release_s=clamps[0], hold_release_s=clamps[1], late_reference=late,
               operating_point=initial, method=method, max_step_s=step, tran=command,
               deck_sha256=sha256(deck.encode()).hexdigest(), samples=len(t), completed_s=float(t[-1]),
               complete=bool(abs(t[-1] - END) < 1e-12), supply_range_V=supply,
               input_min_V=pin_min, minimum_input_headroom_to_VCC_minus_2_V=upper_margin,
               powered_and_in_range=bool(8 <= supply[0] <= supply[1] <= 8.4 and pin_min >= 0 and upper_margin >= 0),
               led_current_range_A=[float(x['LED_A'].min()), float(x['LED_A'].max())],
               final_values={k: float(x[k][-1]) for k in (*READOUT, *INPUTS, 'LED_A')},
               solver_messages=[s for s in log if 'failed' in s or 'aborted' in s or 'Timestep too small' in s])
    return row, t, x


def evaluate(row, t, x, limits):
    assert row['complete'] and row['powered_and_in_range'], row
    certain = np.ones(t.size, dtype=bool)
    possible = certain.copy()
    for key, criteria in limits.items():
        for direction, (lo, hi) in criteria.items():
            if direction == 'minimum':
                possible &= x[key] > lo
                certain &= x[key] > hi
            else:
                possible &= x[key] < hi
                certain &= x[key] < lo

    fault = np.zeros(t.size, dtype=bool)
    held_max = {}
    for node in OUTPUTS:
        # A falling control opens the switch at Vt - Vh = 0.45 V.
        held = x['CL_' + node] > .45
        if held.any():
            held_max[node] = float(x[node][held].max())
            assert held_max[node] < .55, (node, held_max[node])
        fault |= held
    if row['late_reference']:
        fault |= x['REFCMD'] == 0
    fault_indications = int(np.count_nonzero(possible & fault))
    assert not fault_indications, row
    clamps = (row['cmp_release_s'], row['hold_release_s'])
    persistent = END in clamps
    first = float(t[possible][0]) if possible.any() else None
    settled = None
    last_transition = None
    if persistent:
        assert not possible.any(), row
    else:
        assert certain[-1], row
        outside = np.flatnonzero(~certain)
        settled = float(t[outside[-1] + 1]) if outside.size else 0.
        last_transition = max([v + EDGE for v in clamps if v is not None]
                              + [RAMP_END if row['late_reference'] else 0.])
    row.update(first_possible_ready_s=first, continuously_certain_ready_s=settled,
               last_command_edge_end_s=last_transition,
               delay_after_last_fixture_transition_s=None if persistent else max(0., settled - last_transition),
               held_output_max_V=held_max, possible_ready_samples_while_fault_held=fault_indications)
    return row


def main():
    ready_path = SIM / 'preamp-monitor-ready.json'
    cold_path = SIM / 'cold-preamp-sequence.json'
    ready, cold = [json.loads(path.read_text()) for path in (ready_path, cold_path)]
    for old in ready['powered_waves']:
        deck, _ = loaded_monitor_deck(old['raw_V'], old['each_feed_ohm'], old['original_shunt_open'], old['method'])
        assert sha256(deck.encode()).hexdigest() == old['deck_sha256']
    worst_cold = max(row['rail']['pre_max_while_disabled_V'] for row in cold['rows'])
    isolated = (300., worst_cold, (None, RELEASE), False)
    reset.sp.cmd('version')
    version = next(s.strip() for s in reversed(reset.sp.logs) if 'Circuit level simulation program' in s)
    diagnostics = []
    for method, step in [('trap', STEP), ('gear', STEP), ('trap', FINE)]:
        record, _, _ = simulate(*isolated, step, method, initial=None, preserve=not diagnostics)
        diagnostics.append(record)
    # Record two limitations of a soft DC starting guess, at fixed inputs.
    for clamps, late in [((RELEASE, None), False), ((RELEASE, RELEASE), True)]:
        record, _, _ = simulate(300., worst_cold, clamps, late, STEP, initial='nodeset')
        diagnostics.append(record)

    limits = ready['crossing_bounds_V']
    attempts = []
    def powered(case):
        row, t, x = simulate(*case, STEP)
        if not row['complete']:
            attempts.append(row)
            row, t, x = simulate(*case, FINE)
        return evaluate(row, t, x, limits)

    releases = [(None, None), (RELEASE, None), (None, RELEASE), (RELEASE, RELEASE),
                (.001, RELEASE), (RELEASE, .001)]
    rows = [powered(case) for case in product((300., 478.), (worst_cold, 20.), releases, (False, True))]
    stuck = [powered((300., worst_cold, clamps, False)) for clamps in ((END, None), (None, END), (END, END))]
    limiting = max(rows, key=lambda r: r['delay_after_last_fixture_transition_s'])
    case = (limiting['raw_V'], limiting['pre_V'], (limiting['cmp_release_s'], limiting['hold_release_s']),
            limiting['late_reference'])
    refined = evaluate(*simulate(*case, limiting['max_step_s'] / 4), limits)
    dt = abs(refined['continuously_certain_ready_s'] - limiting['continuously_certain_ready_s'])
    dv = max(abs(refined['final_values'][k] - limiting['final_values'][k]) for k in READOUT)
    assert dt <= limiting['max_step_s'] and dv <= .001, (dt, dv)
    data = dict(checkpoint='CB-360', hardware_verified=False, simulator=version,
                scope='Powered release with MON precharged, CB-353 loads, 200 pF per output, '
                      'finite-current behavioral reference and imposed open-collector faults. '
                      'The four-node indication uses six static threshold bounds at saved samples. '
                      'It does not model cold supply behavior, receiver propagation or restart enable.',
                model_datasheet='https://www.ti.com/lit/ds/symlink/lm2903b.pdf',
                prior_deck_hashes_verified=len(ready['powered_waves']),
                cold_to_worst_reset_floor_margin_V=ready['reset_floor_over_full_ready_window_V'] - worst_cold,
                diagnostic_replays=diagnostics, incomplete_powered_attempts=attempts,
                rows=rows, negative_controls=stuck, refined=refined,
                refinement_delta_s=dt, refinement_max_final_delta_V=dv,
                source_sha256={p.name: sha256(p.read_bytes()).hexdigest()
                               for p in (MODEL, cold_path, ready_path, Path(__file__))})
    (SIM / 'preamp-monitor-release.json').write_text(json.dumps(data, indent=1, allow_nan=False) + '\n')
    print(f"CB-360: {len(rows)} release cases, {len(stuck)} persistent controls; refined delta {dt*1e6:.3f} us")


if __name__ == '__main__':
    main()
