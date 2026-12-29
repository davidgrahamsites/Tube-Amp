"""Collect the temperature comparisons. Never change a board or select a supplier."""
import argparse
from hashlib import sha256
import json
import numpy as np
from archive import HERE, source_files, make_loads, physical
from network import Ports, TABS, peak
from margins import boundaries, interval, crossing

OUTPUT = HERE / 'evidence/limits.json'


def group(model, t, mask):
    data = model.loads
    i,k,value = peak(t,mask)
    return dict(count=int(mask.sum()), above=int((t[mask,2:].max(axis=1)>model.goal).sum()),
                peak_C=value, controlling=k, **data.describe(i), margin_K=model.goal-value,
                peak_by_device_C=dict(zip(TABS,t[mask,2:].max(axis=0).tolist())))


def compare(model, trial, pair, added):
    t, check = model.compare(pair,added)
    loads = model.loads
    out = {}
    for kind, fresh in (('projection',False), ('direct',True)):
        out[kind] = []
        for tap in (120,220):
            for step in trial['increments_mA']:
                out[kind].append(group(model,t,loads.mask(tap,step,fresh)))
    i,_,value = peak(t,loads.mask())
    return dict(pair_K_W=pair, added_per_joint_K_W=added, checks=check,
                peak_C=value, uniform_air_at_limit_C=model.air+model.goal-value,
                witness=model.witness(i,t[i],pair,added), **out)


def previous(model, data, results):
    """Reproduce earlier results before charging the T05 increment."""
    old = data['old']['sets']['shielded']['all']
    mask = model.loads.mask(step=0,direct=False)
    peak_error = 0.
    for label,key in (('earlier','earlier'),('primary','target'),('restricted','restricted')):
        t, = [r for r in old['trials'] if r['coefficients'] == key and r['extra_K_W'] == 0.]
        actual = [r for r in results[label]['nominal']['projection'] if not r['increment_mA']]
        assert sum(r['above'] for r in actual) == t['cases_above']
        peak_error = max(peak_error,abs(max(r['peak_C'] for r in actual)-t['peak_C']))
    pair = data['trial']['pairs_K_W']['primary']
    result = crossing(model,mask,lambda x:(pair,x),0.,1.,4)
    delta = abs(result['crossing']-old['room_K_W']['target']['room'])
    assert delta < 1.e-7 and peak_error < 1.e-7
    return dict(peak_error_K=peak_error, prior_contact_limit_K_W=result['crossing'],
                prior_contact_error_K_W=delta)


def assess():
    data, hashes = source_files()
    loads, error = make_loads(data)
    model = Ports(data,loads)
    trial = data['trial']
    add = trial['contact_addition_K_W']
    pairs = trial['pairs_K_W']
    result = {}
    for name,pair in pairs.items():
        analysis = dict(nominal=compare(model,trial,pair,0.), increased=compare(model,trial,pair,add))
        if name in ('primary','lower_coupling'):
            analysis['continuous'] = interval(model,trial['checked_intervals_lower_K_W'],pair,add)
            analysis['limits'] = boundaries(model,pair,add)
        result[name] = analysis
    contacts = dict(nominal=model.contacts.tolist(), upper=(model.contacts+add).tolist(),
                    junction_case=model.case.tolist(), order=TABS)
    return dict(hardware_verified=False, release=False, inputs=hashes, conditions=trial,
                scope='Steady six-port substitution at fixed shielded board losses. Direct cases use the regulator changes only. No thermal measurements or hardware release.',
                projected=int((~loads.direct).sum()), direct=int(loads.direct.sum()),
                U6_recovery_error_K=error, baseline_replay=previous(model,data,result),
                mounting_K_W=contacts, physical=physical(data), cases=result)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true',help='Check the current file without writing it.')
    args = parser.parse_args()
    report = assess()
    content = (json.dumps(report, indent=1, sort_keys=True, allow_nan=False)+'\n').encode()
    if args.verify:
        if content != OUTPUT.read_bytes():
            raise SystemExit('Outdated cooling evidence. Check the source records and environment.')
    else:
        OUTPUT.write_bytes(content)
    print('qualify.py', 'verified' if args.verify else 'wrote', OUTPUT.name, sha256(content).hexdigest())
    for key,row in report['cases'].items():
        print(key,row['nominal']['peak_C'],row['increased']['peak_C'],
              row.get('continuous',{}).get('peak_bound_C'))


if __name__ == '__main__':
    run()
