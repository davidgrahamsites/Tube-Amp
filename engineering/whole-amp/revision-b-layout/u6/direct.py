"""Compare the separate rectifier runs to the projections. Use saved thermal unit responses."""
from study import COOLING, DEVICES, LIMIT_C, lumped, same

DIODE = ('D201', 'D202', 'D203', 'D204')
CONTACTS = ('JC021', 'J1102')
BUS = ('CTRL_AC1', 'CTRL_AC2', 'BRIDGE_POS', 'BRIDGE_NEG')


def lands(meter, i6, i7, ohm):
    """Include all five JC021 poles and all three J1102 poles. Keep the cans external."""
    raw = meter['load_A']['IP']
    watts = {k: meter['diode'][k]['steady_W'] for k in DIODE}
    watts['JC021'] = ohm * (raw**2 + sum(meter['bus'][k]['rms_A']**2 for k in BUS))
    watts['J1102'] = ohm * (i6**2 + (i6+i7)**2 + i7**2)
    return watts


def compare(data, direct, projected):
    """Apply the direct changes in modeled power to the matching steady heat network."""
    n = direct['index']
    load = data['loads']['rows'][n]
    met = direct['meter']
    q = data['limits']['rows'][n]
    old = data['rectifier']['rows'][n]
    assert direct['reference_digest'] == old['model_hash'] == load['digest'] == q['digest']
    assert direct['digest'] == met['model_hash']
    assert (direct['digest'] == q['digest']) == (direct['increment_mA'] == 0)
    assert direct['valid_input'] and direct['mode'] == load['mode']
    assert projected['index'] == n and direct['line_V'] == projected['line_V']
    same(projected['extra_A'], direct['increment_mA'] / 1000.)
    same(direct['U6_out_A'], projected['U6_out_A'])
    same(projected['IP_A'], met['load_A']['IP'])
    same(projected['IN_A'], met['load_A']['IN'])
    same(direct['rms_A'], met['winding_rms_A'], 1.e-7)
    same(direct['U4_V'] - q['U4_V'], direct['positive_V'][0] - q['positive_V'][0])
    same(direct['U5_V'], q['U5_V'])
    same(direct['headroom_V']['U6'], direct['positive_V'][0] - data['limits']['rails']['U6']['high_V'] - .55)
    p6 = direct['positive_V'][1] * (direct['U6_out_A'] + load['ground_A']['U6']) - 14.5 * direct['U6_out_A']
    same(direct['upper_W']['U6'], max(p6, direct['earlier_W']['U6']))
    for scenario, key in (('target', 'target'), ('shielded', 'restricted')):
        check = lumped(direct['upper_W'], scenario)
        for ref in DEVICES:
            same(direct['temperatures_C'][key][ref], check[ref])
    ohm = data['detail']['input']['contact_ohm']
    currents = load['out_A']
    before = lands(old, currents['U6'], currents['U7'], ohm)
    after = lands(met, direct['U6_out_A'], currents['U7'], ohm)
    same(after['J1102'], projected['J1102_W'])
    if n == 102:
        for ref in before:
            same(before[ref], data['detail']['parts'][ref]['W'])
    change = {ref: direct['upper_W'][ref] - q['upper_W'][ref] for ref in DEVICES}
    heat = {}
    for name in COOLING:
        t = data[name]['cases'][n]['j_C']
        h = data['ports']['models'][name]['H']
        heat[name] = {ref: t[ref] + sum(h[i][j] * change[device] for j, device in enumerate(DEVICES, 2))
                      for i, ref in enumerate(DEVICES, 2)}

    # The saved pad responses use one watt at the pads. Scale only ordinary parts by the
    # target deposition fraction. The regulator columns already inject at the junction.
    to_board = data['target']['condition']['to_board']
    assert to_board == .6
    response = data['thermal']
    places = {k: response['order'].index(['power', k]) for k in (*DEVICES, *DIODE, *CONTACTS)}
    unit = {k: response['rows'][i] for k, i in places.items()}
    chips = data['target']['cases'][n]['j_C']
    for ref in DEVICES:
        same(heat['target'][ref], chips[ref] + sum(unit[k]['chip_K_W'][ref] * change[k] for k in DEVICES))
    land_delta = {k: after[k] - before[k] for k in before}
    change.update({k: watts * to_board for k, watts in land_delta.items()})
    result = {ref: chips[ref] + sum(unit[k]['chip_K_W'][ref] * change[k] for k in change)
              for ref in DEVICES}
    pad = {ref: sum(unit[k]['lands_K_W'][i] * change[k] for k in change) for ref, i in places.items()}
    if direct['increment_mA'] == 0:
        for v in change.values():
            same(v, 0., 1.e-6)
    return dict(index=n, increment_mA=direct['increment_mA'], min_positive_V=direct['positive_V'][0],
                max_positive_V=direct['positive_V'][1], min_negative_V=direct['negative_magnitude_V'][0],
                max_negative_V=direct['negative_magnitude_V'][1], rms_A=direct['rms_A'],
                U4_in_V=direct['U4_V'], U5_in_V=direct['U5_V'],
                U6_margin_V=direct['headroom_V']['U6'], direct_U6_W=direct['upper_W']['U6'],
                positive_minus_projection_V=direct['positive_V'][0]-projected['pmin_V'],
                positive_high_minus_projection_V=direct['positive_V'][1]-projected['pmax_V'],
                negative_high_minus_projection_V=direct['negative_magnitude_V'][1]-projected['nmax_V'],
                negative_minus_projection_V=direct['negative_magnitude_V'][0]-projected['nmin_V'],
                rms_minus_projection_A=direct['rms_A']-projected['rms_A'],
                U6_minus_projection_W=direct['upper_W']['U6']-projected['U6_W'],
                delta_regulators_W={k: change[k] for k in DEVICES},
                target_minus_projection_K=max(result.values())-projected['target_peak_C'],
                shielded_minus_projection_K=max(heat['shielded'].values())-projected['shielded_peak_C'],
                junction_only_C=heat, target_with_lands_C=result, added_sources_W=land_delta,
                added_land_mean_K=pad,
                reservoir_W={ref: cap['esr_W'] + cap['leakage_W'] for ref, cap in met['reservoir'].items()})


def summarize(rows):
    return dict(count=len(rows),
                max_positive_V=max(r['max_positive_V'] for r in rows),
                min_negative_V=min(r['min_negative_V'] for r in rows),
                max_negative_V=max(r['max_negative_V'] for r in rows),
                rms_A=max(r['rms_A'] for r in rows),
                min_U4_V=min(r['U4_in_V'] for r in rows),
                min_U5_V=min(r['U5_in_V'] for r in rows),
                max_reservoir_W={k: max(r['reservoir_W'][k] for r in rows) for k in ('C201', 'C208')},
                max_abs_comparison={k: max(abs(r[k]) for r in rows) for k in rows[0] if '_minus_projection_' in k},
                min_positive_V=min(r['min_positive_V'] for r in rows),
                min_U6_margin_V=min(r['U6_margin_V'] for r in rows),
                max_U6_W=max(r['direct_U6_W'] for r in rows),
                max_raw_residual_V=max(abs(r['positive_minus_projection_V']) for r in rows),
                min_raw_residual_V=min(r['positive_minus_projection_V'] for r in rows),
                max_rms_residual_A=max(abs(r['rms_minus_projection_A']) for r in rows),
                target_peak_C=max(max(r['target_with_lands_C'].values()) for r in rows),
                target_U6_C=max(r['target_with_lands_C']['U6'] for r in rows),
                shielded_peak_C=max(max(r['junction_only_C']['shielded'].values()) for r in rows),
                shielded_over=sum(max(r['junction_only_C']['shielded'].values()) > LIMIT_C for r in rows),
                max_target_chip_shift_from_lands_K=max(abs(r['target_with_lands_C'][k] - r['junction_only_C']['target'][k])
                                                       for r in rows for k in DEVICES),
                max_target_land_change_K=max(max(r['added_land_mean_K'].values()) for r in rows))


def replay(data, records):
    selected = {(r['index'], round(1000*r['extra_A'], 9)): r for r in records}
    probes = data['direct']['rows']
    grid = [(r['index'], r['increment_mA']) for r in probes]
    assert len(grid) == len(set(grid))
    points = sorted(set(key[0] for key in grid))
    steps = sorted(set(key[1] for key in grid))
    assert {61, 60, 102, 103, 453, 86, 87, 24}.issubset(points)
    assert {0, 25, 30, 35}.issubset(steps) and len(grid) == len(points)*len(steps)
    results = [compare(data, probe, selected[key]) for probe, key in zip(probes, grid)]
    summaries = {}
    for step in steps:
        summary = summarize([r for r in results if r['increment_mA'] == step])
        prior = data['direct']['totals'][str(step)]
        assert summary['count'] == prior['rows'] and not prior['failed_input']
        same(summary['min_positive_V'], prior['min_positive_V'])
        same(summary['min_negative_V'], prior['min_negative_V'])
        same(summary['rms_A'], prior['max_rms_A'])
        same(summary['max_U6_W'], prior['upper_W']['U6'])
        summaries[str(step)] = summary
    return dict(summary_by_mA=summaries, rows=results)
