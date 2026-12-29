"""Cross-check the archived calibration and fault studies without rerunning SPICE."""
from itertools import product
from math import isclose, sqrt


def curves(chart, currents):
    rows = chart['rows']
    # Compare the original vector chart readout with the exact current function used here.
    for r in rows:
        ia, ig, _ = currents(r['plate_V'], r['screen_V'], r['grid_V'])
        assert abs(1000*ia - r['model_plate_mA']) < 1e-8
        assert abs(1000*ig - r['model_screen_mA']) < 1e-8
        assert abs(1000*ia - r['jj_plate_mA'] - r['plate_error_mA']) < 1e-8
        if 'jj_screen_mA' in r:
            assert abs(1000*ig - r['jj_screen_mA'] - r['screen_error_mA']) < 1e-8

    def summarize(electrode, region):
        name = electrode + '_error_mA'
        eligible = [r for r in rows if name in r and region(r)]
        x = [r[name] for r in eligible]
        return dict(count=len(x), min_mA=min(x), max_mA=max(x),
                    rms_mA=sqrt(sum(y*y for y in x)/len(x)),
                    worst=max(eligible, key=lambda r: abs(r[name])))

    assert len(rows) == 44 and sum('jj_screen_mA' in r for r in rows) == 14
    return dict(all_plate=summarize('plate', lambda r: True),
                all_screen=summarize('screen', lambda r: True),
                knee_plate=summarize('plate', lambda r: r['plate_V'] <= 100),
                low_plate_screen_points=sum('jj_screen_mA' in r and r['plate_V'] < 250 for r in rows),
                minimum_plate_for_screen_data_V=min(r['plate_V'] for r in rows if 'jj_screen_mA' in r))


def static_fault(cases):
    """Solve each resistor current from KCL at the dump. Cross-check each extreme."""
    trials, hot = 0, []
    for row in cases:
        feeds, dump = row['feeds_ohm'], row['dump_ohm']
        # Compute the current at the dump with the feeds replaced by their Thevenin source.
        req = 1/sum(1/r for r in feeds)
        maxima = [0. for _ in feeds]
        for drops in product((0, 1.7), repeat=len(feeds)):
            supply = 515 - req*sum(d/r for r,d in zip(feeds,drops))
            for on in (0.,1.95):
                total = (supply-on)/(req+sum(dump))
                currents = [(515-drop-on-total*sum(dump))/r for r,drop in zip(feeds,drops)]
                assert min(currents)>0 and abs(sum(currents)-total)<1e-10
                for j,(r,current) in enumerate(zip(feeds,currents)):
                    maxima[j] = max(maxima[j], current**2*r)
                trials += 1
        assert all(isclose(x,y,abs_tol=1e-10) for x,y in zip(maxima,row['feed_W'],strict=True))
        assert isclose(515**2/(req+sum(dump)),row['total_W'],abs_tol=1e-10)
        hot.append(max(maxima))
    return dict(cases=len(cases), assignments=trials, feed_W=max(hot),
                over_20W=sum(x>20 for x in hot), shared_W=max(r['total_W'] for r in cases),
                dump_W=[max(r['dump_W'][k] for r in cases) for k in range(2)])


def compare_actions(records):
    joint = list(records['grid-joint']['rows'].values())
    commanded = [r for r in joint if r['timing'] != 'off']
    contacts = records['grid-contact']['table']
    angled = records['grid-angle']['rows']
    assert len(angled)==12 and all(r['contact_ms']==30 for r in angled)
    for r in angled:
        baseline, = [c for c in contacts if (r['line_V'],r['fault'])==(c['line_V'],c['fault'])]
        assert isclose(r['reference_W'],baseline['angle_W'][str(r['shift_deg'])])
    change = records['grid-change']['rows']
    assert len(joint) == 24 and len(commanded)==18 and len(contacts)==4
    assert all(abs(r['end_s']-r['command_s']-.18) < 1e-9 for r in joint)
    return dict(joint_count=len(joint), joint_max_W=max(max(r['plate_W'],r['v6_W']) for r in joint),
                joint_max_at=max(joint, key=lambda r:max(r['plate_W'],r['v6_W']))['file'],
                source_change_only_max_W=max(r['mean_W'] for r in change),
                assisted_count=len(commanded), assisted_max_W=max(r['plate_W'] for r in commanded),
                assisted_dump_peak_W=max(r['dump_B_W'] for r in commanded),
                assisted_dump_J=max(r['dump_B_J'] for r in commanded),
                assisted_pass_W=max(r['pass_W'] for r in commanded),
                contact_at_zero_deg_max_W={k:max(r['delay_W'][k] for r in contacts) for k in ('10','20','30','40')},
                phase_20ms_W=max(max(r['angle_W'].values()) for r in contacts),
                phase_30ms_W=max([r['plate_W'] for r in angled]+[r['delay_W']['30']for r in contacts]),
                phase_30ms_worst=max(angled,key=lambda r:r['plate_W']),
                contact_40ms_over_25W=sum(r['delay_W']['40']>25 for r in contacts),
                contact_40ms_assisted_max_W=max(r['assisted_W']for r in contacts))


def discharge(drain):
    starts = drain['rows']
    assert len(starts)==80 and all(r['spec']['release_s'] is None for r in starts)
    assert len(drain['repeat'])==7
    rows = starts+[q[k] for q in drain['repeat'] for k in ('fine','single')]
    maxima = {k:max(r[k] for r in rows) for k in ('feed_J','dump_J','feed_peak_W','dump_peak_W')}
    for k in ('at5','early'):
        voltages = [q[k]['rebound_pin_V'] for q in drain['repeat']]
        maxima[k+'_rebound_V'] = [min(voltages),max(voltages)]
    return dict(held_cases=len(rows), **maxima)


def stresses(records, currents):
    get = records.__getitem__
    faults = get('grid-faults')['records']
    assert all((r['plate_W']<=25) == r['within_mean_comparison'] for r in faults)
    overload = get('pulse-limits')['rows']
    limits = get('screen-limits')
    drain = get('screen-drain')
    shunts = get('fast-cathode-trip')['equivalent_threshold_A']
    assert len(faults)==63 and len(overload)==14
    assert max(r['max_shunt_A'] for r in faults) < shunts[0]
    source = 374.44
    # An external short to common bypasses the cathode shunt. No source current limit is assumed.
    short = [dict(ohm=r, initial_A=source/r, held_W=source**2/r,
                  held_10ms_J=.01*source**2/r, held_100ms_J=.1*source**2/r)
             for r in (1656,1726,1800,1874,1944)]
    extreme = static_fault(limits['fault']['cases'])
    assert isclose(limits['fault']['summary']['max_feed_W'], extreme['feed_W'])
    heatsink = [dict(air_C=air, mounting_C=100, additional_W=adj,
                     remaining_shared_K_per_W=(100-air)/(extreme['shared_W']+adj))
                for air in (60,70) for adj in (0.,3.253)]
    return dict(curves=curves(get('jj-el34-transfer'), currents),
        open_returns=len(get('socket-paths')['cuts']),
        bias=dict(count=len(faults), over_25W=sum(r['plate_W']>25 for r in faults),
                  largest=max(faults, key=lambda r:r['plate_W']),
                  largest_shunt_A=max(r['max_shunt_A'] for r in faults), trip_A=shunts,
                  **compare_actions(records)),
        separate_pulse=dict(count=len(overload),
            plate_peak_V=max(r['clipped']['plate_peak_V'] for r in overload),
            plate_over_800_V=[dict(line_V=r['line_V'], step=r['step'], peak_V=r['clipped']['plate_peak_V'])
                              for r in overload if r['clipped']['plate_peak_V']>800],
            screen_mean_max_W=max(r['clipped']['screen_W'] for r in overload)),
        pass_short=extreme, selected_resistors=static_fault(limits['selected']['cases']),
        discharge=discharge(drain),
        pin4_to_common_at_374_44V=short, mounting_sensitivity=heatsink)
