"""Score the long-run evidence. Retain the parent four-pulse screen as a separate control."""
from hashlib import sha256
from long_run import fixture, run, N, FIRST, DIR, patch, sys, json
from highline_cases import Captured, regenerate, trials
from highline_limits import startup

E = DIR / 'evidence'


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def deck(v):
    def stop(net):
        raise Captured(net)
    with patch.object(fixture.sp,'load',stop):
        try:
            run(v)
        except Captured as caught:
            return caught.args[0]
    raise AssertionError('No test circuit')


def verify(line):
    p = E / f'train-{line}.json'
    entry = json.loads(p.read_bytes())
    a, r = entry['observed'], entry['result']
    z = a['train']
    startup(r)
    assert entry['line_V'] == r['case']['line'] == line and r['DCR_ohm'] == fixture.LINES[line]
    name = f'direct-{line}-11-0'
    base = regenerate(dict(trials())[name])
    actual = deck(line)
    changes = [(a,b) for a,b in zip(base.splitlines(),actual.splitlines()) if a!=b]
    assert len(actual.splitlines()) == len(base.splitlines())
    assert [b.split()[0] for a,b in changes] == ['Vpulse','Vmeasuretime','Vsampp','Vresolution']
    for a1,b1 in changes:
        assert b1.replace('13.979','13.999') == a1
    assert sha256(actual.encode()).hexdigest() == r['trial_sha256'] == r['net_sha256']
    assert a['end_s'] == 14 and a['min_step_s'] > 0 and r['samples'] == a['samples']
    assert a['port_error_A'] < 2e-6 and a['port_error_V'] < 1e-9 and a['adjust_error_A'] < 1e-10
    assert max(a['threshold_error_V'],a['signal_error_V']) < 1e-9
    assert a['valid'] >= N*100 and sum(w['count'] for w in a['windows']) == r['samples_window']
    assert z['start_s'] == FIRST and abs(z['duration_ms']-N*.04) < 1e-9
    assert z['duration_ms'] >= 1000/(60 if line<180 else 50)
    assert 0 < z['max_step_ns'] < 200 and z['min_regulator_V'] > 3.2 and z['max_confirm'] < .5
    for state in ['open','closed']:
        arm = z[state]
        assert arm['count'] == N and arm['min_samples'] >= 40 and arm['min_width_us'] > 4.75
    assert z['open_min_V'] > .35 and z['closed_max_V'] < .15 and z['gap_mV'] > 0
    assert r['max_signal_V']*1000 <= z['peak_mV'] < 10 and z['pre_pp_mV'] < 1
    assert z['worst_period'] == int((z['worst_time_s']-FIRST)/40e-6)+1
    short = json.loads((DIR.parent/'evidence'/(name+'.json')).read_bytes())
    delta = (z['peak_mV']-short['result']['max_signal_V']*1000)*1000
    assert abs(delta) < 10
    return dict(line_V=line,periods=N,signal_change_uV=delta,threshold_gap_mV=z['gap_mV'],
                port_error_A=a['port_error_A'], digest=digest(p))


if __name__=='__main__':
    assert __debug__
    rows = [verify(v) for v in fixture.LINES]
    result = dict(physical=False, release=False, total=sum(t['periods'] for t in rows),
                  runs=rows, generators={p.name:digest(p) for p in sorted(DIR.glob('*.py'))})
    print(result['total'], min(t['threshold_gap_mV'] for t in rows))
    target = E/'summary.json'
    data = json.dumps(result,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:] == ['--save']:
        target.write_text(data)
    assert data == target.read_text()
