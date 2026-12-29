"""Match the 464 direct results to the archived U6 study. No solver jobs run here."""
from hashlib import sha256
import json
import sys
from archive import E, HERE, L, W, source_files

sys.path.insert(0, str(L / 'u6'))
import capture
import direct
import study


def obtain():
    old, hashes = source_files()
    u, frozen = capture.load()
    assert frozen == old['u6']['sha256_from_whole_amp']
    hashes.update(frozen)

    def fingerprint(path):
        raw = path.read_bytes()
        name = str(path.relative_to(W))
        digest = sha256(raw).hexdigest()
        assert hashes.setdefault(name, digest) == digest
        return raw

    f, b = [json.loads(fingerprint(E / name)) for name in ('carrier-full.json', 'bridge-tab.json')]
    for record in (f,b):
        assert not record['release'] and not record['hardware_verified']
    for name, expected in b['inputs'].items():
        path = W / name
        assert W in path.resolve().parents
        if name not in hashes:
            fingerprint(path)
        assert hashes[name] == expected, name
    adapter = L/'heat/carrier_full.py'
    fingerprint(adapter)
    assert f['inputs'] == {**old['probes']['inputs'],
                           'carrier-supply.json':hashes[str((E/'carrier-supply.json').relative_to(W))],
                           'carrier_full.py':hashes[str(adapter.relative_to(W))]}
    for filename in ('full_input.py','full_heat.py','full_parts.py','full.py'):
        fingerprint(HERE / filename)
    return old, u, f, b, hashes


def check_decks(f, old):
    """Keep the row index for board temperature. Count electrical decks once."""
    rows = f['rows']
    assert len(rows) == f['cases'] == f['totals']['rows'] == 464
    assert f['increment_mA'] == 30 and f['totals']['failed_input'] == 0
    assert len({r['digest'] for r in rows}) == len({r['reference_digest'] for r in rows}) == f['decks'] == 336
    origins = {}
    for i,r in enumerate(rows):
        q = old['limits']['rows'][i]
        assert q['index'] == r['index'] == i and r['increment_mA'] == 30
        assert r['reference_digest'] == q['digest'] and r['valid_input']
        assert r['tap'] == (120 if r['line_V'] < 150 else 220)
        k = r['source_index']
        assert 0 <= k < len(rows) and origins.setdefault(r['digest'],k) == k
        assert dict(rows[k], index=i) == r
    pilot = [p for p in old['probes']['rows'] if p['increment_mA'] == 30]
    assert len(origins) == 336 and len(pilot) == f['original_direct_matches'] == 8
    for p in pilot:
        assert dict(p, source_index=p['index']) == rows[p['index']]
    return len(origins)


def replay(u, f, old):
    """Recover the projection to full precision, then verify every direct measurement record."""
    paths = study.validate(u)
    projected, matched = [], []
    archived = [q for q in old['table'] if float(q['extra_A']) == .030]
    assert len(archived) == 464
    for i,row in enumerate(f['rows']):
        item = study.predict(u,paths,i,study.match(u,i),.030)
        prior = archived[i]
        assert int(prior['index']) == i
        for key in ('U6_out_A','U6_W','pmin_V','nmin_V','rms_A','target_peak_C','shielded_peak_C'):
            study.same(float(prior[key]),item[key],1e-7)
        projected.append(item)
        matched.append(direct.compare(u, row, item))
    summary = direct.summarize(matched)
    for name,old_name in (('min_positive_V','min_positive_V'),('min_negative_V','min_negative_V'),
                          ('rms_A','max_rms_A')):
        study.same(summary[name], f['totals'][old_name])
    study.same(summary['max_U6_W'], f['totals']['upper_W']['U6'])
    return projected, matched, summary
