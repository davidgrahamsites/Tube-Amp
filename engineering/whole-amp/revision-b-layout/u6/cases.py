"""Check the T05 current terms and collect limits across the complete source matrix."""
from study import COOLING, DEVICES, LIMIT_C, MIN_RAW_V, MEASURES, match, predict, same, validate

LOWS = dict(pmin_V=MIN_RAW_V, nmin_V=17.5, U4_in_V=13., U4_margin_V=0.,
            U5_in_V=8., U6_margin_V=0., U7_margin_V=0.)
HIGHS = dict(pmax_V=27., nmax_V=30., rms_A=3.33, U6_out_A=.500, U7_W=15.)
PEAKS = ('IP_A', 'IN_A', 'U6_in_A', 'U6_added_W', 'U7_added_W', 'U6_W',
         'raw_trace_V', 'raw_trace_W', 'output_trace_W', 'output_drop_V', 'JC021_dc_W', 'J1102_W')


def carrier(data):
    """Recover each driver case by balancing energy before converting power to current."""
    source = data['carrier']
    allocation = data['budget']['available_A']
    same(source['available_A'], allocation)
    req = source['request']
    assert (req['pf'], req['low'], req['edge'], req['hz']) == (1000, .7, 0, 20000)
    assert source['sample_count'] == 1 and source['record']['variant'] == 'reference'
    same(req['rise'], 60.)
    same(source['record']['choke_ohm_each'], .0695)
    cycles = source['record']['cycles']
    assert [c['cycle'] for c in cycles] == [17, 18]
    for c in cycles:
        energy_rate = sum(c['losses_W'].values()) + c['receiving_port_W'] + sum(c['stored_W'].values())
        same(c['output_W'], energy_rate + c['error_W'])
        same(c['output_W'], c['common_W'] + c['differential_W'])
        assert abs(c['error_W']) < 5.e-6
        for side in ('low', 'high'):
            warm = req[side] * (1. + .00393 * req['rise'])
            same(c['losses_W'][side], warm * c['rms_A'][side]**2)
    power = max(c['output_W'] for c in cycles)
    ic = max(c['filter_A'] for c in cycles)
    same(source['load']['demand_W'], power)
    same(source['load']['filter_A'], ic)
    table = data['driver']
    bd = table['tables']['BD']['published_by_V']
    values = []
    for active in (False, True):
        key = 'right_on_mA' if active else 'right_off_mA'
        for loss in (0., table['loss_sensitivity_W']):
            want = [s for s in source['scenarios'] if s['right_enabled'] is active and s['unmodeled_W'] == loss]
            assert sorted(s['rail_V'] for s in want) == data['trials']['rail_V']
            amps = {}
            for s in want:
                v = s['rail_V']
                driver = (bd['12'][key] * (18-v) + bd['18'][key] * (v-12)) / 6000.
                quiet = table['separate_analog_trial_A'] + table['protection_trial_A']
                trial = driver + quiet + ic + (power + loss)/v
                same(s['pvcc_A'], driver)
                same(s['analog_and_protection_A'], quiet)
                same(s['peak']['A'], trial)
                same(s['additional_A'], trial - allocation)
                same(s['peak']['left_W'], (allocation - trial)*v)
                amps[str(v)] = trial
            d = max(amps.values()) - allocation
            assert d > 0.
            values.append(dict(right_enabled=active, extra_W=loss, total_by_V_A=amps, increment_A=d))
    return values


def summary(rows):
    """Compare minima and maxima in their own cases. Do not combine separate corners."""
    lows = {k: min(row[k] for row in rows) for k in LOWS}
    highs = {k: max(row[k] for row in rows) for k in (*HIGHS, *PEAKS)}
    fail = {}
    for k, bound in LOWS.items():
        if lows[k] < bound:
            fail[k] = [r['index'] for r in rows if r[k] < bound]
    for k, bound in HIGHS.items():
        if highs[k] > bound:
            fail[k] = [r['index'] for r in rows if r[k] > bound]
    heat = {}
    for name in COOLING:
        peak = name+'_peak_C'
        hottest = max(rows, key=lambda r: r[peak])
        lumped = name+'_lumped_C'
        heat[name] = dict(
            peak_C=hottest[peak], index=hottest['index'],
            junction_C={k: max(r[name+'_'+k+'_C'] for r in rows) for k in DEVICES},
            over_limit=sum(r[peak] > LIMIT_C for r in rows),
            U6_over=sum(r[name+'_U6_C'] > LIMIT_C for r in rows),
            lumped_C=max(r[lumped] for r in rows),
            lumped_over=sum(r[lumped] > LIMIT_C for r in rows))
    bands = {}
    for name, subset in (
        ('120_tap', [r for r in rows if r['line_V'] < 150]),
        ('220_tap', [r for r in rows if r['line_V'] >= 150]),
        ('220_line', [r for r in rows if r['line_V'] == 220])):
        bands[name] = dict(count=len(subset), min_positive_V=min(r['pmin_V'] for r in subset),
                           target_C=max(r['target_peak_C'] for r in subset),
                           shielded_C=max(r['shielded_peak_C'] for r in subset),
                           shielded_misses=sum(r['shielded_peak_C'] > LIMIT_C for r in subset))
    return dict(count=len(rows), minima=lows, maxima=highs, electrical_misses=fail, cooling=heat, bands=bands,
                low_index=min(rows, key=lambda r: r['pmin_V'])['index'],
                max_step_spread_V=max(abs(r['pmin_last_step_V']-r['pmin_V']) for r in rows))


def baseline(data, rates, paths):
    """Use the first raw step to predict the second. Keep its error separate from future cases."""
    errors = {}
    for key in MEASURES:
        diff = [abs(pair[key][0] - pair[key][1]) * .012 for pair in rates]
        errors[key] = dict(worst=max(diff), index=diff.index(max(diff)), row61=diff[61])
    limits = data['limits']['rows']
    cross = {}
    for label, gaps in (
        ('raw', [r['positive_V'][0] - MIN_RAW_V for r in limits]),
        ('U6', [r['headroom_V']['U6'] for r in limits])):
        drops = [gap / -min(s['pmin_V']) for gap, s in zip(gaps, rates)]
        cross[label] = dict(increment_A=min(drops), index=drops.index(min(drops)))
    return dict(available_A=data['budget']['available_A'], profile_A=data['loads']['profiles'],
                floor=LOWS, ceiling=HIGHS, steps_A=[.010, .012], row61_slopes=rates[61],
                prior_prediction_error=errors, linear_crossing=cross, paths=paths,
                U6_settings=data['limits']['rails']['U6'], rows=len(rates),
                unique_decks=len({r['digest'] for r in limits}))


def evaluate(data):
    paths = validate(data)
    rates = [match(data, n) for n in range(len(data['limits']['rows']))]
    driver = carrier(data)
    increments = {a/1000. for a in data['trials']['increment_mA']}
    increments.update(s['increment_A'] for s in driver)
    results, records = [], []
    for increment in sorted(increments):
        rows = [predict(data, paths, n, slopes, increment) for n, slopes in enumerate(rates)]
        idle = [predict(data, paths, n, rates[n], increment, True)
                for n, row in enumerate(rows) if row['mode'] == 'idle']
        assert len(idle) == 128
        records.extend(rows)
        evaluation = summary(rows)
        evaluation['spare_at_14_5_V_W'] = {
            ('right_on' if trial['right_enabled'] else 'right_off') + ('_plus_200mW' if trial['extra_W'] else ''):
            14.5 * (increment - trial['increment_A']) for trial in driver
        }
        guard = summary(idle)
        results.append(dict(increment_A=increment, allocation_A=data['budget']['available_A']+increment,
                            **evaluation, idle_10_42_mA_extra=guard))
    return dict(hardware_verified=False, release=False, baseline=baseline(data, rates, paths),
                method='Use the steeper earlier positive droop and winding rises. Keep the original positive peak for heat. Apply only the U6 and U7 junction increments to the two heat response matrices. Preserve the existing low negative magnitude.',
                carrier=driver, carrier_identity=data['carrier']['record']['case'],
                carrier_input=data['carrier']['request'], trials=results), records
