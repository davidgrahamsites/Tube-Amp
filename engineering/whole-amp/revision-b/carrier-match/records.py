"""Load existing audio requests and archived carrier samples. Start no simulations."""
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
R = D.parent
A = R / 'return-match'
E = R / 'evidence'
H = R / 'return-ripple'
sys.path[:0] = [str(A), str(H)]
import grid
import mean_test
import pair_test
import inputs
import trials
from sample import digest, read


def source():
    ac, ac_checks = grid.anchors()
    screen, prior, tests, points, old, signatures = inputs.inputs()
    controls = trials.controls(prior, tests, points, old)
    fits = {x['case']: x for x in read(E / 'choke-fitted.json')['cases']}
    assert len(ac) == 18 and len(points) == 15 and len(fits) == 54
    references = []
    for a in ac:
        q = a['request']
        fit = fits[a['case']]
        assert q == fit['request']
        analog, = [x for x in prior if all(q[k] == x['request'][k] for k in (
            'pf', 'low', 'side', 'high', 'switch_ohm', 'choke_ohm', 'rise_K'))]
        wire = trials.winding(fit)
        assert wire == trials.winding(analog)
        references.append((a, wire))

    # Only read the request generators. They do not invoke the transient collectors.
    pairs = list(pair_test.requests())
    means = list(mean_test.jobs())
    assert len(pairs) == 13 and len(means) == 8
    jobs = [(f'P{i:02}', q, None) for i, q in enumerate(pairs, 1)]
    jobs += [(f'M{i:02}', q, t) for i, (q, t) in enumerate(means, 1)]
    for _, q, _ in jobs:
        ref = fits[q['anchor']]['request']
        assert all(ref[k] == q[k] for k in ref if k not in ('L_uH', 'C_nF'))
        assert q['parent'] == digest(E / 'choke-fitted.json')
        assert q['equations'] == digest(A / 'pair_ac.py')

    paths = [E / 'pair-ac.json', *(A / name for name in
             ('grid.py', 'balance.py', 'spread.py', 'pair_test.py', 'mean_test.py'))]
    paths += list(D.glob('*.py'))
    for name, expected in read(E / 'pair-ac.json')['sources'].items():
        path, = [p for p in (E/name, A/name, R/'signal'/name) if p.is_file() and digest(p) == expected]
        paths.append(path)
    signatures.update({str(p.relative_to(R.parent.parent)): digest(p) for p in paths})
    idle, = [r for r in screen['values']['budget']['scenarios'] if r['rail_V'] == 15
             and not r['right_enabled'] and r['unmodeled_W'] == 0]
    assert idle['pvcc_A'] == .019
    provenance = dict(hashes=dict(sorted(signatures.items())), audio=ac_checks, carrier=controls,
                      idle_PVCC_A=idle['pvcc_A'], added_supply_W=0.)
    return references, points, jobs, provenance
