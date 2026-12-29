"""Verify the startup matrix against regenerated ngspice decks. Never grant hardware credit."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import sys

from highline_cases import HIGH, identity, trials
from highline_limits import check
from simulate import HERE, E

OLD = HERE.parent / 'evidence'


def read(p):
    return json.loads(p.read_bytes())


def rejects():
    data = read(E / 'diagnostics.json')
    pairs = {(mode, v) for mode in data['tests'] for v in HIGH}
    runs = data['runs']
    assert len(pairs) == len(runs) == 28 and pairs == {(t['trial'], t['line_V']) for t in runs}
    for t in runs:
        assert not t['accepted']
        if t['status'] == 'incomplete':
            assert t['last_s'][-1] < 14 and 'Timestep too small' in t['reason']
        else:
            assert t['status'] == 'timeout' and t['line_V'] == 132 and t['trial'] in ('mirror','allmirror')
    return dict(Counter(t['status'] for t in runs))


def negative_controls(rec):
    tests = [('result','max_signal_V',.01), ('observed','end_s',13.999999),
             ('observed','min_step_s',0), ('observed','port_error_A',2.1e-6),
             ('observed','threshold_error_V',.0001),('observed','windows',rec['observed']['windows'][:3]),
             ('result','limits_met',False), ('result','charge_screen',False)]
    for key, tag, val in tests:
        bad = deepcopy(rec)
        bad[key][tag] = val
        try:
            check(bad)
        except AssertionError:
            continue
        raise AssertionError(f'Accepted a corrupted {tag}')
    return len(tests)


def review():
    entries = dict(trials())
    assert len(entries) == 24
    assert {p.stem for p in E.glob('*.json')} - {'summary','diagnostics'} == set(entries)
    rows, deviations, controls = {}, {}, {}
    decks = set()
    for name, case in entries.items():
        v, r, mode, method, clock, role = case
        rec = read(E / (name+'.json'))
        decks.add(identity(case,rec))
        gap = check(rec)
        a = rec['result']
        peak = a['max_signal_V']*1000
        if role == 'reference':
            pre = read(OLD / f'boot-{v}-{r}-pre.json')
            assert pre['source_sha256'] == a['source_sha256']
            assert abs(a['bank_peak_V'] - pre['bank_peak_V']) < .001
            assert abs(a['pre_end_V'] - pre['pre_end_V']) < .0001
            assert abs(a['third_sense_V'] - pre['third_sense_V']) < .001
            controls[v] = {'pre_end_change_uV': (a['pre_end_V']-pre['pre_end_V'])*1e6}
            if v not in HIGH:
                low = read(OLD / f'boot-{v}-{r}-smooth.json')
                delta = 1e6*(a['max_signal_V']-low['max_signal_V'])
                assert abs(delta) < 10
                controls[v]['old_signal_change_uV'] = delta
        else:
            ref = rows[f'direct-{v}-11-0']
            difference = abs(peak - ref['peak_mV'])*1000
            assert difference < 10 and abs(gap - ref['gap_mV']) < .010
            deviations[role] = max(deviations.get(role,0), difference)
        rows[name] = dict(line_V=v, ohm=r, role=role, peak_mV=peak, gap_mV=gap,
                          end_V=a['pre_end_V'], max_dt_ns=a['max_dt']*1e9,
                          window_samples=a['samples_window'])
    assert len(decks) == len(entries)
    raw = [p for p in E.glob('*.json') if p.name != 'summary.json']
    files = list(HERE.glob('*.py')) + raw
    return dict(hardware=False, release=False, rejected=rejects(),
                negative_checks=negative_controls(read(E / 'direct-132-11-0.json')),
                max_peak_change_uV=deviations, previous=controls, results=rows,
                sha256={str(p.relative_to(HERE)):sha256(p.read_bytes()).hexdigest() for p in sorted(files)})


if __name__ == '__main__':
    assert __debug__
    summary = review()
    target = E / 'summary.json'
    content = json.dumps(summary,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:] == ['--save']:
        target.write_text(content)
    assert target.read_text() == content
    print(len(summary['results']), summary['max_peak_change_uV'], summary['rejected'],summary['negative_checks'])
