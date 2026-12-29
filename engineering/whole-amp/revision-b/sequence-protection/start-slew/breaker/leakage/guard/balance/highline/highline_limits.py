"""Check the parent startup limits and the individual pulse measurements."""
from math import isclose


def startup(r):
    assert r['limits_met'] and r['charge_screen'] and r['first_violation_s'] is None
    assert r['samples'] > 200000 and r['post_samples'] > 100000 and r['max_port_KCL_A'] < 2e-6
    assert 267 < r['pre_end_V'] < 268 and r['t95_s'] < 7
    assert min(r[k] for k in ('third_held_V', 'held_V', 'normal_permit_V')) > .99
    assert r['edge_max_V'] < .33 and r['third_sense_V'] < 1 and r['run_sense']['9'] < .64
    assert 1 < r['pilot_V'] < 3 and 0 < r['max_signal_V'] < .010
    assert r['peak_confirm'] < .5 and r['min_regulator_V'] > 3.2
    assert 0 < r['max_dt'] <= 2e-6 and r['samples_window'] >= 10
    assert r['first_40V_s'] is None and r['first_20V_gate_s'] is None


def pulses(rec):
    r, a = rec['result'], rec['observed']
    t = rec['last']
    assert 0 < a['start_s'] <= r['case']['step'] and a['end_s'] == t[-1] == 14
    assert len(t) == 6 and min(y-x for x,y in zip(t, t[1:])) >= a['min_step_s'] > 0
    assert a['samples'] == r['samples']
    assert a['port_error_V'] < 1e-9 and a['port_error_A'] < 2e-6
    assert a['adjust_error_A'] < 1e-10 and max(a['threshold_error_V'],a['signal_error_V']) < 1e-9
    windows = a['windows']
    assert len(windows) == 4
    assert sum(w['count'] for w in windows) == r['samples_window'] == a['valid']
    assert r['max_dt'] < (rec['resolution_ns'] or 200)*1e-9
    for i,w in enumerate(windows):
        assert abs(w['start_s'] - (13.999854 + 40e-6*i)) < 1e-12
        assert 4.9 < w['span_us'] <= 5.1 and w['count'] >= 40
        assert 1 < w['open_V'] < 3 and w['gap_mV'] > 0
        assert .0 < w['peak_mV'] < 10 <= w['threshold_mV']
        assert w['gap_mV'] >= w['threshold_mV']-w['peak_mV']-1e-9
    assert isclose(max(w['peak_mV'] for w in windows), r['max_signal_V']*1000, abs_tol=1e-9)
    return min(w['gap_mV'] for w in windows)


def check(rec):
    r = rec['result']
    startup(r)
    if 'observed' in rec:
        return pulses(rec)
    assert rec['min_step_s'] > 0 and rec['samples'] == r['samples']
    assert rec['headroom_V'] > .01-r['max_signal_V']-1e-10
    return rec['headroom_V']*1000
