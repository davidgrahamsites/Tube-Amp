"""Reproduce the K stop and inspect only accepted samples. Keep the model files intact."""
from pathlib import Path
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parent
LEVEL = ROOT.parent
paths = sys.path[:]
try:
    from fixture_k import prepare, reference, sw
finally:
    sys.path[:] = paths
assert Path(sw.__file__) == LEVEL / 'switching.py'
sp = sw.sp
ORIGINAL = reference('783')
SPLIT = reference('780H')
OUT = ROOT / 'evidence/diagnose.json'
C150 = 'C150 OT_4 NFB_NODE 22p\n'
DEVICES = ('x13a', 'x13ab20')
INNER = tuple(q + '.' + k for q in DEVICES for k in ('xj1.gi', 'xj1.di', 'ns1'))
NODES = ('srcp', 'srcn', 'legp', 'legn', 'fx_return', 'ot_4', 'speaker', 'nfb_node',
         'k_a', 'k_b', 'pi_p1', 'pi_p2', 'pa_core', 'b_main', 'pb_core',
         'tap_core', 'sec_high') + INNER
DT = 10e-9
FIRST = .25 / 376000 - sw.EDGE / 2
WINDOW = 15


def fixture(label):
    """Check the original inputs before the optional change in solver settings."""
    record = sw.read(reference(label))
    assert not record['completed'] and record['case'] == 'heavier'
    assert record['step_ns'] == 10 and record['carrier_kHz'] == 376
    assert all(sw.sha(sw.WHOLE / f) == digest for f, digest in record['files'].items())
    sp.cmd('set ngbehavior=psa')
    deck, inputs = prepare(label)
    assert sw.fingerprint(deck) == record['receiver'] and inputs['pulses'] == 339
    assert deck.count(C150) == 1
    if label == '783':
        return deck
    # Restore the F options in the isolated receiver. Keep the original K pulse cards.
    strict = '.options method=gear maxord=2 reltol=8e-5 chgtol=1e-13'
    assert label == '780H' and deck.count(strict) == 1
    return deck.replace(strict, '.options method=trap maxord=2')


def sample(deck, stop):
    """Save the accepted steps. The rejected Newton iterates are unavailable."""
    assert all(s in deck for s in ('LPA PA_CORE B_MAIN 10.0\n', 'LPB B_MAIN PB_CORE 10.0\n',
        'KOT LPA LPB LSLOW LSHIGH 1\n', 'R31 OT_4 NFB_NODE 100000.0\n',
        'R150 PRES_STOP PRES_TOP 12k\n', 'Vto=-10 VtoTc=0', 'J1 d g s jfet_650'))
    sp.cmd('set ngbehavior=ps')
    sp.logs.clear()
    sp.load(deck)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save ' + ' '.join('v('+n+')' for n in NODES))
        sp.cmd(f'tran {DT:.12g} {stop:.12g} 0 {DT:.12g}')
        t = np.asarray(sp.vector('time'))
        y = {n: np.asarray(sp.vector('v('+n+')')) for n in NODES}
        errors = [s for s in sp.logs if 'Timestep too small' in s]
        assert len(t) > WINDOW and np.min(np.diff(t)) > 0 and np.max(np.diff(t)) <= DT*1.0001
        assert all(v.shape == t.shape and np.isfinite(v).all() for v in y.values())
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    assert len(errors) == int(t[-1] < stop-1e-12)
    return t, y, errors


def observe(deck, stop):
    t, y, errors = sample(deck, stop)
    # At K=+1 these equally wound, dotted primary halves have identical voltages.
    y['vpa'] = y['pa_core'] - y['b_main']
    y['vpb'] = y['b_main'] - y['pb_core']
    y['vpa_minus_vpb'] = y['vpa'] - y['vpb']
    y['v_r31'] = y['ot_4'] - y['nfb_node']
    for q in DEVICES:
        for suffix, node in (('_gs', 'ns1'), ('_gd', 'xj1.di')):
            y[q+suffix] = y[q+'.xj1.gi'] - y[q+'.'+node]
            assert np.max(y[q+suffix]) < -10
    before = int(np.argmin(abs(t-FIRST)))
    assert abs(t[before]-FIRST) < 1e-16
    peak = int(np.argmax(np.abs(y['vpa_minus_vpb'])))
    volts = {k: dict(last=float(v[-1]), last_15_span=float(np.ptp(v[-WINDOW:])),
                     min=float(v.min()), max=float(v.max()))
             for k, v in y.items() if k not in INNER}
    tail = [dict(t_s=float(t[i]), dt_s=float(t[i]-t[i-1]),
                 vpa_V=float(y['vpa'][i]), vpb_V=float(y['vpb'][i]),
                 residual_V=float(y['vpa_minus_vpb'][i])) for i in range(-5, 0)]
    return dict(deck=sw.fingerprint(deck), options=[s for s in deck.splitlines() if s.startswith('.options ')],
                C150_present=C150 in deck, requested_s=stop, stop_s=float(t[-1]), points=len(t),
                completed=not errors, solver_messages=errors, first_edge_index=before,
                min_accepted_step_s=float(np.diff(t).min()), last_five_steps=tail,
                max_abs_primary_residual_V=float(abs(y['vpa_minus_vpb'][peak])),
                peak_residual_time_s=float(t[peak]), voltage_V=volts)


def diagnose():
    original = sw.read(ORIGINAL)
    full = fixture('783')
    baseline = observe(full, sw.STOP)
    assert baseline['deck'] == original['receiver'] and baseline['solver_messages'] == [original['failure']]
    assert all(baseline[k] == original[k] for k in ('points', 'stop_s', 'completed'))
    assert baseline['points'] == 75 and baseline['voltage_V']['srcp']['max'] == 0
    # A small second run explains the discrepancy seen after the first edge.
    split = observe(fixture('780H'), sw.STOP)
    assert not split['completed'] and split['points'] == 78
    assert split['last_five_steps'][-1]['residual_V'] < -.001
    assert split['voltage_V']['x13a_gs']['last_15_span'] < 1e-10
    assert split['voltage_V']['x13a_gd']['last_15_span'] < 1e-10
    # Change only C150 in memory. The shorter run is a sensitivity test.
    control = observe(full.replace(C150, ''), 55e-6)
    assert control['completed'] and abs(control['stop_s']-55e-6) < 1e-12
    assert not control['C150_present'] and control['voltage_V']['srcp']['max'] >= 14.99
    return dict(sw.report([Path(__file__), ORIGINAL, SPLIT, ROOT/'fixture_k.py', LEVEL/'loaded.py', Path(sw.__file__)]),
        purpose='Inspect accepted steps only. The last rejected solver iterate is unavailable.',
        runtime='option itl4=300 method=gear', carrier_kHz=376, edge_ns=4,
        first_edge_s=FIRST, step_limit_ns=10, channel_threshold_V=-10, span_samples=WINDOW,
        primary_residual='V(PA_CORE,B_MAIN) minus V(B_MAIN,PB_CORE). Ideal result is 0 V.',
        original_783pF=baseline, split_780pF_F_options=split, control_783pF_without_C150=control,
        limit='C150 removal is a sensitivity control only. Keep C150. No board change or hardware acceptance.')


if __name__ == '__main__':
    assert __debug__ and len(sys.argv) == 2 and sys.argv[1] in ('--save', '--check')
    result = diagnose()
    if sys.argv[1] == '--save':
        OUT.write_text(json.dumps(result, indent=1, allow_nan=False)+'\n')
    assert sw.read(OUT) == result
    print('diagnose.py verified original stop, split stop and 55 us sensitivity control')
