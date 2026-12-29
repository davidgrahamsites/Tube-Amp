"""Reduce one pair of B1 windows without reconstructing missing waveforms."""
from math import isclose, sqrt


def deviation(row, field):
    # A small outward allowance protects cancellation when a DC rail has no ripple.
    moment = row['rms_' + field] ** 2
    variance = moment - row['mean_' + field] ** 2
    assert variance > -1e-12 * max(moment, 1e-24)
    return sqrt(max(0., variance) + 1e-13 * moment)


def terminal(w, side):
    """One socket. Retain the signs of the external probe cards."""
    i = 'AB'.index(side)
    k = side.lower()
    label = 'V' + str(5 + i)
    cards, derived = w['cards'], w['derived']

    def take(ref, a, b, ohms=None):
        row = cards[ref]
        assert row['nodes'] == [a, b], (ref, row['nodes'])
        if ohms is not None:
            assert float(row['value']) == ohms, ref
            assert isclose(ohms * row['rms_A'] ** 2, row['mean_W'], rel_tol=1e-9)
            assert isclose(ohms * row['mean_A'], row['mean_V'], abs_tol=1e-10)
        return row

    wire = take('RP' + side, 'ot_p' + k, 'p' + k + '_w', 90.52235)
    feed = take(f'R{41+i}', 'screen_limited', 'el34_s' + k, 1874)
    diode = take('Dsteer' + side, 'el34_s' + k, 'screen_mon')
    stop = take(f'R{36+i}', f'grid_{k}_feed', 'el34_g' + k, 1500)
    leak = take(f'R{33+i}', f'grid_{k}_feed', 'bias_grid', 220000)
    grid_cap = take(f'C{23+i}', f'pi_p{1+i}', f'grid_{k}_feed')
    shunt = take(f'R{110+i}', 'sense_' + k, '0', 1)
    bypass = take('Clocal_' + side, 'k_' + k, 'sense_' + k)
    release = take('Rrelease_' + side, 'k_' + k, 'sense_' + k)
    assert bypass['value'] == '220u' and release['value'] == '100k'
    monitor = take('Cmonitor', 'screen_mon', '0')
    cathode = shunt['mean_V'] + bypass['mean_V']
    sigma_k = deviation(bypass, 'V') + deviation(shunt, 'V')
    # v_s - v_k = v_d + v_m - v_k. The monitor leg current is i_d.
    removed = diode['mean_W'] + (monitor['mean_V'] - cathode) * diode['mean_A']
    span = deviation(diode, 'A') * (deviation(monitor, 'V') + sigma_k)
    proxy = derived[label + '_screen_feed_W']
    screen = proxy - removed
    ia, ig2, ig1 = -wire['mean_A'], feed['mean_A']-diode['mean_A'], stop['mean_A']
    grid_error = grid_cap['mean_A'] - leak['mean_A'] - ig1
    residual = ia + ig2 + ig1 - shunt['mean_A']
    # Alternate path from supplied power less resistor heat and cathode work.
    bus = w['nodes']['screen_limited']
    check = (bus['mean']-cathode) * feed['mean_A'] - feed['mean_W']
    ripple = sqrt(max(0., bus['rms']**2 - bus['mean']**2) + 1e-13*bus['rms']**2)
    tolerance = (sigma_k + ripple) * deviation(feed, 'A')
    assert abs(proxy-check) <= tolerance + 1e-10
    assert abs(residual) < 1e-6 and abs(grid_error) < 1e-6
    assert removed > span and screen > span and ia > 0 and ig2 > 0
    plate = derived[label+'_plate_W']
    limiter = w.get('additional_W', {}).get(k)
    counted = plate+screen+feed['mean_W']+stop['mean_W']+shunt['mean_W']+release['mean_W']
    return dict(plate_terminal_W=plate, plate_mean_A=ia,
        plate_current_weighted_V=plate/ia, plate_wire_rms_A=wire['rms_A'],
        plate_wire_peak_A=wire['peak_A'], plate_wire_W=wire['mean_W'],
        feed_proxy_W=proxy, monitor_removed_W=removed, diode_mean_A=diode['mean_A'],
        diode_W=diode['mean_W'], screen_mean_A=ig2, screen_terminal_W=screen,
        covariance_bound_W=span, to_8W_min_W=8-screen-span,
        screen_mean_V=bus['mean']-feed['mean_V']-cathode,
        proxy_balance_error_W=proxy-check, proxy_balance_bound_W=tolerance,
        feed_rms_A=feed['rms_A'], feed_mean_A=feed['mean_A'], feed_peak_A=feed['peak_A'],
        feed_peak_V=1874*feed['peak_A'], feed_peak_W=1874*feed['peak_A']**2,
        feed_resistor_W=feed['mean_W'], cathode_V=cathode,
        bypass_V=bypass['mean_V'], bypass_rms_A=bypass['rms_A'],
        bypass_peak_A=bypass['peak_A'], bypass_drift_W=bypass['energy_drift_W'],
        release_W=release['mean_W'], limiter_W=limiter,
        counted_socket_and_electrodes_W=counted+limiter if limiter is not None else None,
        shunt_mean_A=shunt['mean_A'], shunt_rms_A=shunt['rms_A'], shunt_peak_A=shunt['peak_A'],
        shunt_W=shunt['mean_W'], shunt_peak_W=shunt['peak_A']**2,
        grid_drop_V=leak['mean_V'], grid_return_W=leak['mean_W'],
        grid_stopper_W=stop['mean_W'], grid_stopper_peak_V=1500*stop['peak_A'],
        grid_mean_A=ig1, grid_peak_A=stop['peak_A'], grid_rms_A=stop['rms_A'],
        grid_node_error_A=grid_error, terminal_error_A=residual)


def window(w):
    c = w['cards']
    assert w['span_s'] == .1 and c['RLOAD']['value'] == '8.0'
    for name,top,bottom,value in (
            ('Rmonitor','screen_mon','0','4.0249meg'),('Cmonitor','screen_mon','0','3.3e-07'),
            ('Rmon_a_screen_mon','screen_mon','proof_ref','12.02meg'),
            ('Rmon_b_screen_mon','screen_mon','proof_ref','12.02meg'),
            ('Rdumpoff','screen_mon','scr_off','3300'),('Routcap','screen_limited','scr_co','47'),
            ('Coutcap','scr_co','0','100n'),('Rdivider','screen_limited','0','150704.99')):
        assert c[name]['nodes']==[top,bottom] and c[name]['value']==value
    a, b = (terminal(w, n) for n in 'AB')
    # Both proof taps also draw from the monitor.
    monitor_error = sum(c['Dsteer'+n]['mean_A'] for n in 'AB') - sum(
        c[x]['mean_A'] for x in ('Cmonitor','Rmonitor','Rdumpoff','Rmon_a_screen_mon','Rmon_b_screen_mon'))
    assert abs(monitor_error) < 1e-6
    di = a['plate_mean_A']-b['plate_mean_A']
    dv = a['plate_current_weighted_V']-b['plate_current_weighted_V']
    di_term = di*(a['plate_current_weighted_V']+b['plate_current_weighted_V'])/2
    dv_term = dv*(a['plate_mean_A']+b['plate_mean_A'])/2
    dp = a['plate_terminal_W']-b['plate_terminal_W']
    assert abs(di_term+dv_term-dp)<1e-10
    return dict(end_s=w['end_s'], samples=w['samples'], fundamental_W=w['fundamental_W'],
        total_endpoint_W=w['speaker_W'], monitor_V=c['Cmonitor']['mean_V'],
        monitor_peak_V=c['Rmonitor']['peak_A']*4.0249e6, source_mean_V=c['Rdivider']['mean_V'],
        monitor_error_A=monitor_error,
        winding_dc_difference_A=di, plate_difference_W=dp,
        current_difference_term_W=di_term, weighted_voltage_term_W=dv_term, V5=a, V6=b)
