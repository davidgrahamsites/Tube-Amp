"""Evaluate error and body stress for a Kelvin-mounted shunt. No I/O or control logic."""
from itertools import product
from math import prod, sqrt, isclose


def endpoints(fractions):
    """All errors are positive magnitudes. Bound both directions without cancellation."""
    assert all(0 <= f < 1 for f in fractions)
    pair = [prod(1 + s*f for f in fractions) for s in (-1, 1)]
    # Exhaustive independent signed cases catch sign mistakes in a revised budget.
    corners = [prod(1+s*f for s, f in zip(signs, fractions, strict=True))
               for signs in product((-1, 1), repeat=len(fractions))]
    assert pair == [min(corners), max(corners)]
    return pair


def headroom(factors, requirement):
    """Largest two-sided extra gain magnitude allowed by a stated goal."""
    a, b = endpoints(factors)
    return min((1+requirement)/b - 1, 1 - (1-requirement)/a)


def gain_case(model, part, mode, ppm, ceiling):
    """A fitted assembly removes initial spread and solder shift only at the fit point."""
    test = model['screen']
    initial = 0 if mode == 'fit' else part['initial']
    added = model['solder_test']['max_fraction'] if mode == 'solder' else 0
    assert mode in ('fit', 'raw', 'solder')
    factors = dict(initial=initial, solder_heat=added, life=model['life']['max_fraction'],
                   TCR=test['departure_K']*ppm*1e-6, electronics=test['electronics'],
                   kelvin=test['kelvin'])
    bounds = endpoints(list(factors.values()))
    gain = max(1-bounds[0], bounds[1]-1)
    stripped = [f for k, f in factors.items() if k != 'kelvin']
    return dict(mpn=part['mpn'], mode=mode, ppm_K=ppm, allowances=factors,
                factor=bounds, gain=gain, within_target=gain<=test['preferred_gain'],
                below_ceiling=gain<ceiling, kelvin_to_target=headroom(stripped, test['preferred_gain']),
                kelvin_to_ceiling=headroom(stripped, ceiling))


def power_limit(model, terminal_C):
    start, knee, zero = model['terminal_derating_C']
    if not start <= terminal_C <= zero:
        raise ValueError('Temperature outside the published power curve')
    return model['limit_W'] * min(1, (zero-terminal_C)/(zero-knee))


def physical(model, part, ppm, half_count, peaks):
    """No calibration can remove real heating or restore a clipped converter."""
    test = model['screen']
    low, high = endpoints([part['initial'], model['solder_test']['max_fraction'],
                           model['life']['max_fraction'], test['departure_K']*ppm*1e-6])
    rlo, rhi = [model['ohm']*v for v in (low, high)]
    limit = model['limit_A']
    power = rhi*limit**2
    _, knee, zero = model['terminal_derating_C']
    crossover = zero - (zero-knee)*power/model['limit_W']
    assert isclose(power_limit(model, crossover), power)
    derating = {}
    for temp in (knee, model['TCR_reference_C']+test['departure_K'], model['TCR_test_limits_C'][1]):
        allowed = power_limit(model, temp)
        # Above 95 °C increase the physical resistance bound for the larger excursion.
        departure = max(test['departure_K'], abs(temp-model['TCR_reference_C']))
        resistance = model['ohm']*endpoints([part['initial'], model['solder_test']['max_fraction'],
                                        model['life']['max_fraction'], departure*ppm*1e-6])[1]
        derating[str(temp)] = dict(W=allowed, resistance_ohm=resistance,
                                     continuous_A=min(limit, sqrt(allowed/resistance)),
                                     margin_W=allowed-limit**2*resistance)
    measured_slope = rhi*(1+test['kelvin'])*(1+test['electronics'])
    offset = test['offset_V']+half_count
    range_A = (test['full_scale_V']-offset)/measured_slope
    assert abs(range_A*measured_slope + offset - test['full_scale_V']) < 1e-12
    return dict(mpn=part['mpn'], ppm_K=ppm, resistance_ohm=[rlo, rhi],
                layout_max_equivalent_uohm=1e6*test['kelvin']*rlo,
                max_shunt_loss_W=power, max_shunt_drop_V=rhi*limit,
                max_terminal_at_limit_C=crossover, current_by_terminal_C=derating,
                input_equivalent_at_limit_V=measured_slope*limit+offset,
                no_clip_screen_A=range_A,
                source_inputs={k:dict(peak_A=i, upper_input_equivalent_V=i*measured_slope+offset,
                                      upper_body_peak_W=rhi*i**2)
                               for k,i in peaks.items()})


def interval_heat(cases, resistance):
    """Keep existing current fixed for the resistance sensitivity."""
    result = {}
    for key, v in cases.items():
        dt = v['end_s']-v['start_s']
        assert isclose(v['rms_A']**2*dt, v['A2s'])
        assert isclose(v['W']*dt, v['J'])
        result[key] = dict(peak_W=v['peak_A']**2*resistance,
                           mean_W=v['rms_A']**2*resistance,
                           energy_J=v['A2s']*resistance)
    return result
