"""Check the existing home load options at a stated total waveform power. No replacement design."""
from itertools import combinations_with_replacement
from math import isclose


def worst(branches,series,nominal=12.,tolerance=.05):
    """For one element, check every distinct allocation of high and low resistor endpoints."""
    low,high=nominal*(1-tolerance),nominal*(1+tolerance)
    peers=series-1
    assert branches>=2 and peers*low>high
    # The hot part has resistance r. Its series companions have total resistance a.
    # The derivative with respect to r has the sign of a+(a*a-r*r)*G, positive here.
    # Lower companion resistance and lower other-branch conductance each increase its share.
    r=high
    total=r+peers*low
    conductance=(branches-1)/(4*high)
    fraction=r/(total*(1+total*conductance))
    # Independent check at 1 W. Resolve parallel resistance, voltage and currents separately.
    values=[]
    active_other=[n*high+(4-n)*low for n in range(5)]
    for others in combinations_with_replacement(active_other,branches-1):
        for n in range(series):
            for target in (low,high):
                this=target+n*high+(peers-n)*low
                v=(1/(1/this+sum(1/other for other in others)))**.5
                trial=(v/this)**2*target
                assert abs(sum((v/o)**2*o for o in (*others,this))-1)<1e-12
                values.append(trial)
    assert isclose(max(values),fraction,abs_tol=1e-12)
    return dict(connected_branches=branches,active_series=series,
                distinct_checks=len(values),largest_fraction=fraction,
                corresponding_load_ohm=1/(1/total+conductance))


def compare(offer,paths):
    bank=offer['diy_resistor_bank']
    n=bank['nominal']
    cap=offer['home_max_continuous_total_W']
    assert (n['resistor_ohm'],n['resistors_per_branch'],n['parallel_branches'],n['load_ohm'])==(12,4,6,8)
    assert cap==26 and bank['maker_rating_W_per_part_at_or_below_70C_ambient']==3
    assert offer['rated_resistance_ohm']==8 and offer['free_air_W_at_25_C']==30
    assert offer['specified_heatsink_W_at_25_C']==100
    assert not bank['bench_verified'] and not offer['bench_verified']
    scenarios={'intact':worst(6,4),'one_open':worst(5,4),'one_short':worst(6,3)}
    loose=8.4*12.6/45.6**2
    assert cap*loose<n['resistor_W_conservative_bound_for_5pct_units_at_26W_total']
    assert loose>scenarios['intact']['largest_fraction']
    rows={}
    for name,windows in paths.items():
        if not name.startswith('drive-'):
            continue
        high=max(windows,key=lambda w:w['load']['resistor_W'])
        total=high['load']['resistor_W']
        rows[name]=dict(end_s=high['end_s'],load_W=total,ratio_to_project_limit=total/cap,
              above_project_limit_W=total-cap,largest_100ms_J=.1*total,
              equal_bank_W=total/24,loose_bound_W=total*loose,
              fixed_total_worst_W={k:f['largest_fraction']*total for k,f in scenarios.items()},
              short_nominal_at_fixed_voltage_W=high['load']['rms_V']**2/(3**2*12))
    return dict(project_cap_W=cap,per_element_W=3,ambient_limit_C=70,
        free_air_25C_W=offer['free_air_W_at_25_C'],free_air_40C_W=offer['free_air_W_at_40_C'],
        specified_sink_25C_W=offer['specified_heatsink_W_at_25_C'],bank_5pct=scenarios,
        cases=rows,hardware_verified=False,release=False,
        scope='Existing 25 W home-test fixtures. Same total power in all tolerance and fault trials unless labeled fixed voltage.')
