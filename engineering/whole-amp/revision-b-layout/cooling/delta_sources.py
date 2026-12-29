"""Bind the two preserved supply runs and the separate trial return current budgets."""
from hashlib import sha256
import json
from archive import W, L, E, R, HERE, physical
from full_input import check_decks, obtain, study
from full import REPORT, CASES
from delta_budget import budgets

RUN = E/'carrier-35.json'
INC = 35
PROBES = {61,60,102,103,453,86,87,24}


def step_pairs(baseline, candidate, pilot_rows):
    """Hold source assignment and board row fixed. Never rescale an invalid feed."""
    new = candidate['rows']
    assert len(new) == candidate['cases'] == candidate['totals']['rows'] == 464
    assert not candidate['release'] and not candidate['hardware_verified']
    assert candidate['increment_mA'] == INC
    assert set(pilot_rows) == PROBES and candidate['original_direct_matches'] == len(PROBES)
    old = baseline['rows']
    for i, (a,b) in enumerate(zip(old,new,strict=True)):
        assert a['index'] == b['index'] == i and b['increment_mA'] == INC
        assert all(b[k] == a[k] for k in ('tap','line_V','mode','path','reference_digest','source_index'))
        assert b['digest'] != a['digest'] and b['digest'] == b['meter']['model_hash']
        assert dict(new[b['source_index']], index=i) == b
        if i in pilot_rows:
            assert b == dict(pilot_rows[i],source_index=i)
        study.same(b['U6_out_A'] - a['U6_out_A'], .005)
        for k, change in (('IP',.005),('IN',0.)):
            study.same(b['meter']['load_A'][k] - a['meter']['load_A'][k], change)
    assert len({r['digest'] for r in new}) == candidate['decks'] == 336
    assert {r['digest'] for r in new}.isdisjoint(r['digest'] for r in old)
    return old,new


def collect(pilot):
    old,u,f,bridge,hashes = obtain()
    assert check_decks(f,old) == 336
    published = json.loads(REPORT.read_text())
    assert published['inputs'] == hashes and published['extra_mA'] == 30
    assert not published['release'] and not published['hardware_verified']

    def read(path):
        raw = path.read_bytes()
        key = str(path.relative_to(W))
        digest = sha256(raw).hexdigest()
        assert hashes.setdefault(key,digest) == digest
        return raw

    def digest(path):
        read(path)
        return hashes[str(path.relative_to(W))]

    assert published['full_csv_sha256'] == digest(CASES)
    read(REPORT)
    for name in ('delta_sources.py','delta_budget.py','delta_thermal.py','delta.py'):
        read(HERE/name)
    def audio(name):
        data = json.loads(read(R/name))
        assert not data['release'] and not data['hardware_verified']
        for key,value in data['inputs'].items():
            assert digest((R.parent/'signal' if key.endswith('.py') else R)/key) == value, key
        return data

    trial = budgets(u,audio('choke-fitted.json'),audio('carrier-audio.json'))
    probes = {q['index']:q for q in old['probes']['rows'] if q['increment_mA']==INC}
    assert set(probes)==PROBES and len(probes)==8
    if pilot:
        rows = ([f['rows'][i] for i in sorted(PROBES)],
                [dict(probes[i],source_index=i) for i in sorted(PROBES)])
        runs = (None,None)
    else:
        record = json.loads(read(RUN))
        assert record['inputs'] == {**f['inputs'],'carrier-full.json':digest(E/'carrier-full.json'),
                                    'carrier_35.py':digest(L/'heat/carrier_35.py')}
        rows = step_pairs(f,record,probes)
        runs = (f,record)
    return old,u,rows,runs,trial,physical(old),hashes
