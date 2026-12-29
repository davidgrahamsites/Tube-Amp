"""Compare static feed-drop indications. No circuit edits, release or threshold choices."""
from math import sqrt
from itertools import product

import charge_guard


def verify_paths(wires,paths):
    required = {'JP023.1':'SCREEN_LIMITED','JP023.2':'SCREEN_MON',
                'JP024.3':'SCREEN_LIMITED','JP025.3':'SCREEN_LIMITED',
                'JP024.4':'SCREEN_MON','JP025.4':'SCREEN_MON'}
    pins = {row['Drawing contact']:row['Net'] for row in wires}
    for p,k in required.items():
        assert pins[p]==k
    assert not {'EL34_SA','EL34_SB'} & set(pins.values())
    trial = {row['reference_pin']:row['proposed_tap'] for row in paths['pins'] if row['channel'] in (3,4)}
    assert trial=={'JP024.3':'SCREEN_LIMITED before Routcap','JP025.3':'Coutcap.1',
                   'JP024.4':'Cmonitor.1','JP025.4':'Cmonitor.1'}
    return dict(scheduled=required,independent_return_trial=trial)


def channels(budget, calculator):
    """Reconstruct one proposed voltage channel by nodal analysis. Check the inverse too."""
    cases = list(calculator.corners())
    assert len(cases)==64
    results=[]
    for upper,lower,gain,pedestal,offset,leak in cases:
        # (V-tap)/upper + (pedestal-tap)/lower = leak.
        def indicated(v):
            tap=(v/upper+pedestal/lower-leak)/(1/upper+1/lower)
            return 1.65+601*((tap-pedestal)*gain+offset)
        delta=indicated(1)-indicated(0)
        b=indicated(0)
        assert delta>0
        for v in (0.,149.,374.44,515.):
            out=delta*v+b
            direct=1.65+601*calculator.adc_for_rail(v,(upper,lower,gain,pedestal,offset,leak))
            assert abs(out-direct)<3e-10
            true=calculator.rail_from_indication(out,(upper,lower,gain,pedestal,offset,leak))
            assert abs(true-v)<3e-10
        results.append((delta,b))
    limits=budget['high']['zero_V']
    assert abs(min(b for a,b in results)-limits[0])<1e-9
    assert abs(max(b for a,b in results)-limits[1])<1e-9
    return results


def indicated_range(drop, pairs, top=515.):
    """Use both ends of every constant-drop segment in the allowed source/pin square."""
    assert 0<=drop<=top
    # At constant drop, source and pin rise together. Each error combination is affine.
    # At fixed source, the indicated drop increases as the pin voltage falls.
    y=[a*s+b-c*(s-drop)-d for (a,b),(c,d) in pairs for s in (drop,top)]
    return min(y),max(y)


def crossing(indication,pairs,top=515.):
    """Find the true drop where the lowest hot reading just touches the warm bound."""
    # Invert the two affine expressions at S=D and S=top. Both slopes are positive.
    value=max(max((indication-b+d)/a,(indication-(a-c)*top-b+d)/c)
              for (a,b),(c,d) in pairs)
    assert abs(indicated_range(value,pairs,top)[0]-indication)<1e-9
    return value


def hidden_fault(window):
    """Two possible dark-tube states at identical common readings under the allowed diode drops."""
    s,m = window['source_mean_V'],window['monitor_V']
    current=m/4.0249e6+2*(m-1.65)/12.02e6+100e-6
    fits=[]
    for n in (1,2):
        d=s-m-1874*current/n
        assert 0<d<1.7
        # Recover the final monitor voltage starting at zero using the charge equation.
        run=charge_guard.exposure(s,1874,330e-9,n,d,150.)
        reconstructed=run['final_monitor_if_no_trip_V']
        assert abs(reconstructed-m)<1e-10
        fits.append(dict(conducting=n,steer_V=d,recovered_monitor_V=reconstructed))
    return dict(reference='drive-220-64 mean pair only',source_V=s,monitor_V=m,
                monitor_load_A=current,fits=fits)


def partial_fault(source, resistance, leakage=1000.):
    """A finite fault to common, with the screen electrode itself drawing no current."""
    current=source/(resistance+leakage)
    pin=current*leakage
    feed=current**2*resistance
    fault=current**2*leakage
    assert abs((source-pin)**2/resistance-feed)<1e-10 and abs(source*current-fault-feed)<1e-10
    return dict(source_V=source,resistance_ohm=resistance,fault_ohm=leakage,pin_V=pin,
                feed_drop_V=source-pin,current_A=current,feed_W=feed,fault_W=fault)


def compare(legs, channels, limits):
    """Bound positive feed heat only. Floor and ceiling errors can occur on different units."""
    pairs=list(product(channels,repeat=2))
    max_error=max(abs((a-1)*x+b) for a,b in channels for x in (0.,515.))
    normal=max(q['feed_peak_V'] for q in legs)
    current=max(q['feed_peak_A'] for q in legs)
    warm=indicated_range(normal,pairs)[1]
    # Independent, looser proof by triangle inequality on two separate voltage errors.
    assert warm<=normal+2*max_error+1e-9
    rows=[]
    edges={}
    for group in ('selected','fault'):
        resistors={r for case in limits[group]['cases'] for r in case['feeds_ohm']}
        low,high=min(resistors),max(resistors)
        # At fixed neighboring voltages, an increasing static load draws less current
        # as the screen falls. Bound by the larger drop at constant current, and the
        # larger current at constant drop. Coupled changes and diode storage are excluded.
        frozen_drop=normal*max(1.,high/1874)
        frozen_current=normal/min(1874,low)
        frozen_warm=indicated_range(frozen_drop,pairs)[1]
        touch=crossing(frozen_warm,pairs)
        edges[group]=dict(true_V=touch,limiting_W=touch**2/low,
                          conservative_W=(frozen_drop+4*max_error)**2/low)
        for watts in (10.,20.,50.):
            minimum=sqrt(watts*low)
            hot=indicated_range(minimum,pairs)[0]
            assert hot>=minimum-2*max_error-1e-9
            rows.append(dict(group=group,resistance_ohm=[low,high],power_W=watts,
                 first_drop_V=minimum,min_current_A=sqrt(watts/high),
                 true_current_gap_A=sqrt(watts/high)-current,
                 hot_indication_min_V=hot,indicated_gap_V=hot-warm,
                 extra_per_result_V=max(0.,(hot-warm)/2),
                 conservative_gap_V=minimum-normal-4*max_error,
                 frozen_peak_V=frozen_drop, frozen_current_A=frozen_current,
                 frozen_indicated_max_V=frozen_warm, frozen_indicated_gap_V=hot-frozen_warm,
                 frozen_conservative_gap_V=minimum-frozen_drop-4*max_error,
                 frozen_current_gap_A=sqrt(watts/high)-frozen_current))
    return dict(pair_corners=len(pairs),error_per_node_V=max_error,domain_V=[0.,515.],edges=edges,
              warm_drop_V=normal,warm_current_A=current,warm_indication_max_V=warm,
              reference_short_indication_V=indicated_range(374.44,pairs,374.44),rows=rows)


def study(profiles, records, wires, calculator):
    limits=records['screen-limits']
    monitor=records['screen-guard-drive']
    high=monitor['trip_window_V']
    assert abs(monitor['total_delay_s']-limits['guard'])<1e-12
    assert abs(monitor['raw_for_timing_V']-limits['start_V'])<1e-9
    paths=verify_paths(wires,records['monitor-paths'])
    sensor=channels(records['monitor-range'],calculator)
    windows=[w for p in profiles.values() for w in p['windows']]
    legs=[w[k] for w in windows for k in ('V5','V6')]
    detector=compare(legs,sensor,limits)
    largest=detector['warm_drop_V']
    burst=records['pulse-limits']['rows']
    pulses=max(sqrt(1874*r['screen_resistor_peak_W']) for r in burst)
    assert pulses<=largest
    summary=dict(windows=len(windows),legs=len(legs),burst_records=len(burst),burst_peak_V=pulses,
       mean_source_min_V=min(w['source_mean_V'] for w in windows),
       mean_pin_min_V=min(r['screen_mean_V']+r['cathode_V'] for r in legs),
       mean_monitor_min_V=min(w['monitor_V'] for w in windows),
       monitor_peak_V=max(w['monitor_peak_V'] for w in windows),
       maximum_by_tube={k:max(w[k]['feed_peak_V'] for w in windows) for k in ('V5','V6')})
    exposures=[]
    for source,r in product((374.44,515.),(1656,1726,1874,1944)):
        watts=source**2/r
        exposures.append(dict(V=source,ohm=r,short_A=source/r,held_W=watts,
                at_20ms_J=.02*watts,at_100ms_J=.1*watts,
                independent_cap_J=.5*100e-9*source**2*r/(r+47)))
    assert summary['monitor_peak_V']<high[0]
    return dict(paths=paths,warm=summary,high_screen_trip_V=high,
         early_cathode_trip_A=records['fast-cathode-trip']['equivalent_threshold_A'][0],
         budget=detector,short=exposures,charge=charge_guard.envelope(largest,high[0]),
         ambiguous=hidden_fault(profiles['drive-220-64']['windows'][-1]),
         partial=[partial_fault(374.44,r) for r in (1656,1726,1874,1944)],
         scope='Static error study for a hypothetical pair of independent readings. No threshold or time setting.')
