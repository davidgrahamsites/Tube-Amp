"""Compare existing positive-power records with published single-device limits.
No circuit execution, SOA curve interpolation or adjustment of saved data.
"""
import math

SOURCE = {
    'pass': {'type':'IXTP3N100D2', 'reference':'DS100184E (4/17), pages 1, 2, 5, fig. 16',
        'url':'https://www.littelfuse.com/assetdocs/littelfuse-discrete-mosfets-ixt-3n100-datasheet?assetguid=f0dbe4a2-4395-4958-a595-7cdc8d2662e1',
        'junction_C':150., 'drain_V':1000., 'gate_V':20., 'Rjc_K_per_W':1.,
        'case_C':75., 'plot_min_V':10., 'graph_check_V':500., 'graph_check_A':.1,
        'test_V':800., 'test_A':.094, 'test_s':5.},
    'switch': {'type':'STF2N95K5','reference':'DS14515 Rev 1, pages 2, 5, figs. 1, 2',
        'url':'https://www.st.com/resource/en/datasheet/stf2n95k5.pdf',
        'junction_C':150., 'drain_V':950., 'pulsed_A':8., 'Rjc_K_per_W':6.25,
        'case_C':25., 'graph_check_V':500., 'graph_check_A':.1, 'graph_s':.010,
        'read_upper_k':.25},
    'regulator': {'type':'LM317LZ/NOPB','reference':'SNVS775L, pages 4 and 5, TO-92',
        'url':'https://www.ti.com/lit/ds/symlink/lm317l-n.pdf',
        'junction_C':125., 'absolute_delta_V':40., 'table_W':.625,
        'long_leads_K_per_W':180., 'short_leads_K_per_W':160.,
        'minimum_limit_at_3_to_13_V_A':.1, 'minimum_limit_at_40_V_A':.025}
}
COMMAND_S = 7.
RAMP_S = .002
FULL_ON_OHM = 12.5


def power(p, span):
    v, a, w, e = [p[k] for k in ('peak_abs_V','peak_abs_A','peak_W','energy_J')]
    assert all(math.isfinite(q) and q>=0 for q in (v,a,w,e))
    assert 0 < w <= v*a + 1.e-9 and e <= w*span + 1.e-8
    return dict(**p, independent_product_W=v*a, mean_over_window_W=e/span,
                equivalent_s=e/w)


def pass_device(p):
    ref=SOURCE['pass']
    rise=p['peak_W']*ref['Rjc_K_per_W']
    voltage=p['peak_abs_V']
    # Compare only the high-field corner. Figure 16 starts at 10 V.
    sample=None
    if voltage>=ref['plot_min_V']:
        sample=voltage<=ref['graph_check_V'] and p['peak_abs_A']<=ref['graph_check_A']
    return dict(peak_rise_at_fixed_case_K=rise,
        ideal_fixed_case_peak_C=ref['case_C']+rise,
        high_corner_inside_visual_DC_check=sample,
        below_drain_rating=voltage<ref['drain_V'])


def switch(p):
    ref=SOURCE['switch']
    assert 0 < RAMP_S <= ref['graph_s']
    # Model conductance reaches 1/12.5 S plus a negligible leakage after 2 ms.
    # Combine a deliberately long 10 ms pulse comparison with an all-time channel allowance.
    hold=FULL_ON_OHM*p['peak_abs_A']**2
    edge=ref['Rjc_K_per_W']*ref['read_upper_k']*p['peak_W']
    box=p['peak_abs_V']<=ref['graph_check_V'] and p['peak_abs_A']<=ref['graph_check_A']
    return dict(edge_inside_visual_10ms_check=box, post_command_max_W=hold,
        post_command_min_J=max(0.,p['energy_J']-RAMP_S*p['peak_W']),
        estimated_edge_rise_K=edge, hold_rise_K=hold*ref['Rjc_K_per_W'],
        comparison_peak_C=ref['case_C']+edge+hold*ref['Rjc_K_per_W'],
        below_drain_rating=p['peak_abs_V']<ref['drain_V'])


def regulator(p):
    ref=SOURCE['regulator']
    maxair=ref['junction_C']-ref['long_leads_K_per_W']*p['peak_W']
    return dict(absolute_delta_margin_V=ref['absolute_delta_V']-p['peak_abs_V'],
        table_margin_W=ref['table_W']-p['peak_W'],
        long_lead_air_for_peak_C=maxair,
        short_lead_air_for_peak_C=ref['junction_C']-ref['short_leads_K_per_W']*p['peak_W'])


def screen(data):
    case=data['case']
    duration=case['end']-COMMAND_S
    violation=data['first_violation_s']
    if violation is not None:
        assert 0<violation<duration
        duration=violation
    assert data['limits_met']==(violation is None)
    stages=dict(first=data['pass_parts'][0], second=data['pass_parts'][1],
        cutoff=data['cutoff'], regulator=data['regulator'], series_feed=data['series_feed'])
    items={r:power(row,duration)for r,row in stages.items()}
    summary=dict(window_s=duration, gate_V=data['max_abs_Vgs_V'], devices=items,
                 first_limit_s=violation, release=False, qualified=False)
    if violation is not None:
        # The ideal-switch control is truncated at the first violation.
        # Do not use it to estimate heat or rate real parts.
        summary['decision']='reject'
        return summary
    summary['decision']='hold'
    summary['screen']={
        'first':pass_device(items['first']),
        'second':pass_device(items['second']),
        'cutoff':switch(items['cutoff']),
        'regulator':regulator(items['regulator']),
        'pass_gate_headroom_V':SOURCE['pass']['gate_V']-data['max_abs_Vgs_V']
    }
    return summary
