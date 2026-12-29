"""Project one extra DC load. Keep the archived wiring and the two cooling cases."""
from math import isclose

DEVICES = ('U4', 'U5', 'U6', 'U7')
SINKS = ('SK624', 'SK426')
COOLING = ('target', 'shielded')
MEASURES = ('pmin_V', 'pmax_V', 'nmin_V', 'nmax_V', 'rms_A')
OUTPUT_V = dict(U4=11.4, U5=4.75, U6=14.5, U7=14.25)
AIR_C = 70.
LIMIT_C = 97.
MIN_RAW_V = 16.
REGULATION_V = .55


def same(actual, expected, error=1.e-9):
    assert isclose(actual, expected, rel_tol=0., abs_tol=error), (actual, expected)


def lumped(power, cooling):
    """Independent two-sink check at the Revision B limits."""
    a, b = (1., 2.) if cooling == 'target' else (2., 3.5)
    solo = power['U4']
    share = power['U5'] + power['U6'] + power['U7']
    t4 = AIR_C + a * solo + .5 * share
    ts = AIR_C + b * share + .5 * solo
    return dict(U4=t4 + 3.75 * solo, U5=ts + 6. * power['U5'],
                U6=ts + 4. * power['U6'], U7=ts + 5.75 * power['U7'])


def validate(data):
    rails = data['limits']['rails']
    same(rails['U6']['high_V'], .408 + .000051 * 291990 * 1.005)
    same(rails['U6']['low_V'], .392 + .000049 * 291990 * .995)
    assert rails['U6']['high_with_set_A'] <= .00127
    assert data['limits']['profiles'] == data['loads']['profiles']
    assert data['ports']['terminals'] == list(SINKS + DEVICES)
    arrays = [data['bank']['cases'], data['pickup']['regulated'], data['jack']['regulated']]
    arrays.extend(data[k]['rows'] for k in ('jack', 'pickup', 'limits', 'loads'))
    arrays.extend(data[k]['cases'] for k in COOLING)
    assert all(len(rows) == 464 for rows in arrays)
    assert len(set(r['digest'] for r in data['jack']['rows'])) == 336

    # Compare the target thermal columns to an independent one-watt source record.
    refs = data['thermal']
    for name in COOLING:
        env = data[name]
        model = data['ports']['models'][name]
        assert model['settings'] == env['condition'] and env['mm'] == 1.
        same(env['target_C'], LIMIT_C)
        same(model['settings']['air'], AIR_C)
        for i, key in enumerate(SINKS + DEVICES):
            case = env['cases'][102]
            same(model['nodes_C'][i], (case['sink_C'] if i < 2 else case['j_C'])[key], 1.e-6)
            for j in range(6):
                same(model['H'][i][j], model['H'][j][i], 1.e-6)
                assert model['H'][i][j] > 0.
            if name == 'target':
                assert refs['case'] == env['condition'] and refs['grid_mm'] == 1.
                for j, ref in enumerate(DEVICES, 2):
                    row = refs['rows'][refs['order'].index(['power', ref])]
                    same(model['H'][i][j], row['sink_K_W' if i < 2 else 'chip_K_W'][key], 1.e-6)

    detail = data['detail']
    assert detail['input']['index'] == 102 and detail['condition'] == data['target']['condition']
    fixture = detail['paths']['power']
    output = fixture['+15V']
    assert output['probe_source'] == 'U6.3' and output['probe_sink'] == 'J1102.1'
    ports = data['enable']['group']
    assert data['copper']['pcb_hash'] == data['enable']['geometry_hash']
    assert ports['net'] == 'CTRL_RAW'
    assert ports['anchor'] == 'JC021.1' and ports['sinks'] == ['JC032.1', 'U6.5', 'U6.6']
    contact = detail['input']['contact_ohm']
    same(contact, .010)
    return dict(output_ohm=output['probe_mohm'] / 1000.,
                raw_ohm=ports['terminal_ohm'], contact_ohm=contact)


def measures(row):
    return (*row['pos_V'], *row['neg_magnitude_V'], row['rms_A'])


def match(data, index):
    """Match the two earlier steps by case, charging state, conditions and hash."""
    b = data['bank']['cases'][index]
    x = b['row']
    y, z, a, q = (data[k]['rows'][index] for k in ('pickup', 'jack', 'loads', 'limits'))
    assert b['i'] == y['index'] == z['index'] == a['index'] == q['index'] == index
    assert x['digest'] == y['prior_deck'] and z['original'] == b['old']
    assert len({r['digest'] for r in (x, y, z)}) == 3
    assert b['esr'] == y['esr'] == z['esr']
    for k in ('case', 'empty', 'line_V', 'tap', 'path', 'added_A', 'max_feed_A', 'method', 'U5_input_V'):
        assert x[k] == y[k] == z[k], (index, k)
    for r in (x, y, z):
        assert r['KCL_A'] < 1.e-5 and not r['old'] and all(r['checks'].values())
    same(x['added_A'], .010)
    same(y['raw_A'] - x['raw_A'], .010)
    same(z['raw_A'] - y['raw_A'], .012)
    assert q['digest'] == a['digest'] == z['digest']
    assert q['positive_V'] == z['pos_V'] and q['negative_magnitude_V'] == z['neg_magnitude_V']
    assert a['mode'] == q['mode'] == z['delivered_load']['name']
    current, ground = a['out_A'], a['ground_A']
    same(current['U4'] + ground['U4'], z['max_feed_A'])
    same(a['extra_U6_A'], data['budget']['available_A'])
    same(current['U6'], current['U7'] + a['preload_U6_A'] + a['extra_U6_A'])
    same(a['raw_A']['IP'], a['other_raw_A']['positive'] + z['max_feed_A'] + current['U6'] + ground['U6'])
    same(a['raw_A']['IN'], a['other_raw_A']['negative'] + current['U7'] + ground['U7'])
    for ref in DEVICES:
        peak = q['upper_V'][ref] * (current[ref] + ground[ref]) - OUTPUT_V[ref] * current[ref]
        same(peak, q['peak_W'][ref])
        same(q['upper_W'][ref], max(peak, q['earlier_W'][ref]))
    for k in COOLING:
        record = data[k]['cases'][index]
        assert record['index'] == index and record['rectifier'] == z['digest']
        assert record['mode'] == a['mode'] and record['line_V'] == z['line_V']
        estimate = lumped(q['upper_W'], k)
        for ref, t in q['temperatures_C']['target' if k == 'target' else 'restricted'].items():
            same(t, estimate[ref])
    previous = data['pickup']['regulated'][index]
    assert previous['digest'] == y['digest'] and data['jack']['regulated'][index]['digest'] == z['digest']
    same(q['U4_V'] - previous['U4_V'], z['pos_V'][0] - y['pos_V'][0])
    same(q['U5_V'], previous['U5_V'])
    slopes = {}
    for key, u, v, w in zip(MEASURES, measures(x), measures(y), measures(z)):
        first, last = (v - u) / .010, (w - v) / .012
        assert (max(first, last) < 0 if key.startswith('p') else min(first, last) > 0)
        slopes[key] = (first, last)
    return slopes


def board_paths(path, i4, i6_in, ip, i6, i7):
    """Keep the local B1 losses independent of the historical delivery allowance."""
    r = path['raw_ohm']
    contact = path['contact_ohm']
    currents = (i4, i6_in - .000035, .000035)
    drops = [sum(a*b for a, b in zip(row, currents)) for row in r]
    raw_drop = drops[1]
    copper = sum(a*b for a, b in zip(currents, drops))
    j1102 = contact * (i6**2 + (i6 + i7)**2 + i7**2)
    drop = path['output_ohm'] * i6 + contact * (i6 + (i6 + i7))
    return dict(raw_trace_W=copper, raw_trace_V=raw_drop, JC021_dc_W=contact*ip**2,
                output_trace_W=path['output_ohm'] * i6**2, J1102_W=j1102, output_drop_V=drop)


def predict(data, paths, index, slopes, increment, idle_guard=False):
    """Shift a steady positive load. Do not credit cooler silicon as voltage falls."""
    a, q, z = (data[k]['rows'][index] for k in ('loads', 'limits', 'jack'))
    assert increment >= 0.
    i, g = a['out_A'], a['ground_A']
    guard = 0.
    if idle_guard:
        assert a['mode'] == 'idle'
        guard = .00127 + .01040 - a['preload_U6_A'] - g['U6']
        same(guard, .01042)
    delta = increment + guard
    pmin = z['pos_V'][0] + min(slopes['pmin_V']) * delta
    pmax = z['pos_V'][1] + max(slopes['pmax_V']) * delta
    nmin = z['neg_magnitude_V'][0]  # Keep the old low corner. Take no credit for a rising magnitude.
    rise = max(slopes['nmax_V']) * delta
    nmax = z['neg_magnitude_V'][1] + rise
    rms = z['rms_A'] + max(slopes['rms_A']) * delta
    u4 = q['U4_V'] + (pmin - z['pos_V'][0])
    i6 = i['U6'] + increment
    ip = a['raw_A']['IP'] + delta
    pin = i['U6'] + g['U6'] + delta
    same(ip, z['max_feed_A'] + pin + a['other_raw_A']['positive'])
    rails = data['limits']['rails']
    branch = board_paths(paths, z['max_feed_A'], pin, ip, i6, i['U7'])
    if index == 102 and increment == 0.:
        detail = data['detail']
        for key, tag in (('output_trace_W', '+15V'), ('raw_trace_W', 'CTRL_RAW')):
            same(branch[key], detail['paths']['power'][tag]['W'])
        same(branch['J1102_W'], detail['parts']['J1102']['W'])
        same(q['upper_W']['U6'], detail['parts']['U6']['W'])
        same(ip, detail['parts']['JC021']['inputs']['pole_A'][0])

    # Use the larger archived power plus incremental heat. Count all guard current as heat.
    d6 = (z['pos_V'][1] - OUTPUT_V['U6']) * increment + z['pos_V'][1] * guard
    d7 = rise * (i['U7'] + g['U7'])
    watts = dict(q['upper_W'])
    watts['U6'] += d6
    watts['U7'] += d7
    assert watts['U6'] + 1.e-9 >= pmax * pin - OUTPUT_V['U6'] * i6
    same(z['pos_V'][1] * delta, d6 + OUTPUT_V['U6'] * increment)

    row = dict(index=index, mode=a['mode'], line_V=z['line_V'], extra_A=increment,
               IP_A=ip, IN_A=a['raw_A']['IN'], U6_in_A=pin, U6_out_A=i6,
               pmin_V=pmin, pmax_V=pmax, nmin_V=nmin, nmax_V=nmax, rms_A=rms,
               U4_in_V=u4, U5_in_V=q['U5_V'], U4_margin_V=u4-rails['U4']['high_V']-REGULATION_V,
               U6_margin_V=pmin-rails['U6']['high_V']-REGULATION_V, U7_margin_V=nmin-17.5,
               U6_added_W=d6, U7_added_W=d7, U6_W=watts['U6'], U7_W=watts['U7'],
               pmin_last_step_V=z['pos_V'][0]+slopes['pmin_V'][1]*delta, **branch)
    for k in COOLING:
        model = data['ports']['models'][k]
        base = data[k]['cases'][index]
        for pos, ref in enumerate(SINKS + DEVICES):
            h = model['H'][pos]
            start = (base['sink_C'] if pos < 2 else base['j_C'])[ref]
            row[k+'_'+ref+'_C'] = start + h[4]*d6 + h[5]*d7
        row[k+'_lumped_C'] = max(lumped(watts, k).values())
        row[k+'_peak_C'] = max(row[k+'_'+ref+'_C'] for ref in DEVICES)
    return row
