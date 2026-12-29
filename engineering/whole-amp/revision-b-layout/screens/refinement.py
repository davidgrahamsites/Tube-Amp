"""Compare like-for-like adaptive solver grids. The probe count is not a sample rate."""
FIELDS=('plate_terminal_W','screen_terminal_W','feed_proxy_W','monitor_removed_W',
        'screen_mean_A','feed_resistor_W','feed_peak_A','plate_mean_A',
        'limiter_W','shunt_mean_A','shunt_peak_A','grid_mean_A','grid_drop_V',
        'grid_stopper_W','grid_stopper_peak_V','bypass_rms_A')


def difference(low,high):
    change=high-low
    return dict(coarse=low,fine=high,change=change,
                relative_pct=100*change/abs(low) if low else None)


def compare(coarse,fine):
    assert coarse['fixture']==fine['fixture']
    assert coarse['line_V']==fine['line_V']==220
    assert coarse['filter_pF']==fine['filter_pF']==1470
    assert coarse['drive_mVpk']==fine['drive_mVpk']
    assert coarse['steps']*2==fine['steps']
    pairs=[]
    for low,high in zip(coarse['windows'],fine['windows'],strict=True):
        assert high['end_s']==low['end_s']
        pair=dict(end_s=high['end_s'],samples=[low['samples'],high['samples']])
        for k in ('fundamental_W','total_endpoint_W','plate_difference_W','winding_dc_difference_A'):
            pair[k]=difference(low[k],high[k])
        for side in ('V5','V6'):
            pair[side]={key:difference(low[side][key],high[side][key]) for key in FIELDS
                        if low[side][key] is not None and high[side][key] is not None}
            # Bound the signed change in pin power despite the missing coarse cross product.
            span=low[side]['covariance_bound_W']+high[side]['covariance_bound_W']
            estimate=pair[side]['screen_terminal_W']['change']
            pair[side]['screen_terminal_W']['possible_change_W']=[estimate-span,estimate+span]
        pairs.append(pair)
    return dict(fixture=fine['fixture'],windows=pairs,steps=[coarse['steps'],fine['steps']],
                step_limit_us=[1000/coarse['steps'],1000/fine['steps']])


def grids(rows):
    return {key:compare(rows[before],rows[after]) for key,before,after in (
        ('drive_64_128','drive-220-64','drive-220-128'),
        ('clean_64_128','clean-220-64','waves-220-128'),
        ('clean_128_256','waves-220-128','waves-220-256'))}


def remaining(rows):
    expected=['drive-132-64','half-132-64','half-242-64']
    return dict(connected=[key for key in expected if key in rows],
                pending=[key for key in expected if key not in rows])
