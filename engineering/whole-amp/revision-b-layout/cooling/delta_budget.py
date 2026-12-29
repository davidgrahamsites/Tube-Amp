"""Compare the saved current allowances. Leave all simulated board loads unchanged."""
from full_input import study


def check_load(summary, record):
    assert summary['name'] == record['case']
    assert [j['cycle'] for j in record['cycles']] == [17, 18]
    for output, sample in [('filter_A', 'filter_A'), ('demand_W', 'output_W')]:
        study.same(summary[output], max(j[sample] for j in record['cycles']))


def evaluate(initial, source, samples):
    """Reconstruct all 12 recorded current scenarios from individual filter and load meters."""
    assert not source['release'] and not source['hardware_verified']
    assert source['inputs'] == initial['inputs']
    allocation = source['available_A']
    study.same(allocation, initial['available_A'])
    assert len(samples) == len({v['name'] for v in samples})
    rows = source['scenarios']
    conditions = {(v['rail_V'], v['right_enabled'], v['unmodeled_W']) for v in rows}
    assert len(rows) == 12 and len(conditions) == 12
    selected = {}
    for r in rows:
        rail, loss = r['rail_V'], r['unmodeled_W']
        currents = {k['name']: r['pvcc_A'] + r['analog_and_protection_A'] + k['filter_A']
                    + (loss+k['demand_W'])/rail for k in samples}
        peak = max(currents.values())
        study.same(peak, r['peak']['A'])
        study.same(peak, currents[r['peak']['test']])
        steps = {str(n): dict(margin_mA=(allocation-peak)*1000+n,
                              over=sum(x > allocation+n/1000 for x in currents.values()))
                 for n in (0, 30, 35)}
        assert steps['0']['over'] == r['over']
        if 'over_plus_30mA' in r:
            assert steps['30']['over'] == r['over_plus_30mA']
        if 'over_by_step' in r:
            assert {k:v['over'] for k,v in steps.items()} == r['over_by_step']
        if (rail, loss) == (14.5, .2):
            sample, = [v for v in samples if v['name'] == r['peak']['test']]
            selected[str(r['right_enabled'])] = dict(test=sample['name'], peak_mA=peak*1000,
                filter_A=sample['filter_A'], demand_W=sample['demand_W'], pvcc_A=r['pvcc_A'],
                analog_and_protection_A=r['analog_and_protection_A'], steps=steps)
    assert set(selected) == {'True', 'False'}
    study.same(max(x['peak']['A']*1000 for x in rows), selected['True']['peak_mA'])
    return dict(sample_count=len(samples), at_14_5V_extra_0_2W=selected)


def budgets(u, fitted, archive):
    initial = u['carrier']
    assert {v['extra_U6_A'] for v in u['loads']['rows']} == {initial['available_A']}
    loads = fitted['values']['loads']
    assert len(loads) == len(fitted['cases']) == 54
    for r, c in zip(loads, fitted['cases'], strict=True):
        assert c['request']['part'] == '744325650'
        check_load(r, c)
    assert len(archive['records']) == 108 and initial['record'] in [x['data'] for x in archive['records']]
    old = {}
    resistance = {'reference': .0695, 'typical': .0604, 'warm': .0695*(1+.00393*60)}
    for name in ('screen', 'typical', 'warm', 'full'):
        variant = 'reference' if name in ('screen', 'full') else name
        group = archive['groups'][name]
        selected = []
        for entry in archive['records']:
            c = entry['data']
            first_screen = (c['hz'], c['steps']) == (20000, 1200)
            if c['variant'] != variant or first_screen != (name != 'full'):
                continue
            study.same(c['choke_ohm_each'], resistance[variant])
            check_load(entry['summary'], c)
            selected.append(entry['summary'])
        assert len(selected) == group['cases'] == (54 if name == 'full' else 18)
        old[name] = evaluate(initial, group['budget'], selected)
    return dict(base_mA=initial['available_A']*1000,
                pilot_10uH=evaluate(initial, initial, [initial['load']]),
                archive_10uH=old, first_54_6p5uH=evaluate(initial, fitted['values']['budget'], loads))
