"""Regenerate the circuit for each retained result before scoring it."""
from hashlib import sha256
from simulate import LINES, run, sp, patch
from cross import solve, CASES

HIGH = (132, 242)


def trials():
    for v, r in LINES.items():
        yield f'direct-{v}-11-0', (v, r, 'direct', 11, 0, 'reference')
        yield f'direct-{v}-11-100', (v, r, 'direct', 11, 100, 'finer')
        yield f'winding-{v}-{135-r}', (v, 135-r, 'direct', 11, 0, 'winding')
        if v in HIGH:
            yield f'direct-{v}-13-50', (v, r, 'direct', 13, 50, 'tighter')
            for mode in ['floating', 'directflip']:
                yield f'{mode}-{v}-11-0', (v, r, mode, 11, 0, 'ports')
            for mode in CASES:
                yield f'original-{v}-{mode}', (v, r, mode, 11, 0, 'original')


class Captured(Exception):
    """End a dry run at the simulator boundary."""


def regenerate(case):
    v, r, mode, method, clock, role = case

    def stop(deck):
        raise Captured(deck)

    with patch.object(sp, 'load', stop):
        try:
            if role == 'original':
                solve(v, mode)
            else:
                run(v, mode, method, clock, r)
        except Captured as e:
            return e.args[0]
    raise AssertionError('No circuit was sent to ngspice.')


def identity(case, rec):
    v, r, mode, method, clock, role = case
    circuit = regenerate(case)
    data = rec['result']
    assert data['trial_sha256'] == data['net_sha256'] == sha256(circuit.encode()).hexdigest()
    assert (v, r, mode) == (rec['line_V'], data['DCR_ohm'], rec['mode'])
    assert data['case'] == dict(line=v, step=40e-6 if method == 11 else 25e-6, end=14)
    assert data['config'] == dict(hot=True, tau=23, edge=.33, method=method,
                                   switch='smooth', rs=105, ron=.3, trip=.021)
    assert circuit.count('Btripref pthreshold 0 V=max(.010,V(memoryp)*.035)') == 1
    assert 'Vtripref pthreshold' not in circuit
    assert 'Vsampp trackp 0 PULSE(1 0 13.999844 50n 50n 17u 40u)' in circuit
    assert 'Bpilot screen upstream I=V(screen,upstream)/(105-(105-105*0.3/(105+0.3))' in circuit
    if role == 'original':
        assert '.subckt PREPASS IN OUT' in circuit and 'EcopyIN' not in circuit
        assert '.options ' + CASES[mode] in circuit
    else:
        assert (rec['method'],rec['resolution_ns']) == (method,clock)
        assert '.options bypass=0 chgtol=1e-13' in circuit
        assert 'BREG REGIN 0 I=max(0,min(.2,min((V(REGIN,0)-3)/1,(1.25-(-V(ADJ)))*1000)))' in circuit
        assert 'RLOW ADJ below 48890' in circuit
        for node, ref in [('IN','pin'), ('below','0')]:
            ext, loc = ref+' pout', node+' 0'
            if mode == 'directflip':
                ext, loc = loc, ext
            assert f'Ecopy{node} {loc} {ext} 1\nFfeed{node} {ext} Ecopy{node} -1' in circuit
    return data['net_sha256']
