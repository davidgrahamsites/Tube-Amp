"""Bound transformer protection after a two-point calibration of its existing shunt."""
from hashlib import sha256
from math import prod
import json
from pathlib import Path


SIM = Path(__file__).resolve().parents[1] / 'simulation'


def gain_range(life, temperature, electronics):
    return [prod(1 + sign * value for value in (life, temperature, electronics)) for sign in (-1, 1)]


def indicated_bounds(current, gain, offset, half_count):
    delta = (offset + half_count) / .100
    return max(0, current * (1-gain) - delta), current * (1+gain) + delta


def main():
    path = SIM / 'preamp-winding-threshold.json'
    prior = json.loads(path.read_text())
    adc = json.loads((SIM / 'winding-sensor-margin.json').read_text())
    old_gain = adc['acceptance_gain_error']
    old_offset = adc['acceptance_offset_V']
    gain, offset = .020, .000100
    assert old_gain == .025 and old_offset == .000200
    high_scale = (1 + gain) / (1 + old_gain)
    low_scale = (1 - gain) / (1 - old_gain)
    half_count = .300 / (2 * (2**23 - 1))
    assert offset + half_count <= min(high_scale, low_scale) * (old_offset + half_count)
    # Pointwise inequalities propagate through squaring, positive averaging
    # and RMS. An old late trip therefore also bounds the new late trip.
    for index in range(30001):
        i = index / 10000
        old_lower, old_upper = indicated_bounds(i, old_gain, old_offset, half_count)
        new_lower, new_upper = indicated_bounds(i, gain, offset, half_count)
        assert new_lower + 1e-12 >= low_scale * old_lower
        assert new_upper <= high_scale * old_upper + 1e-12

    # The near-limit true current is at least 248 mA. Upper-bound the
    # underread using that lowest current because (1-low_scale) is negative.
    near_underread = low_scale * prior['maximum_near_rating_underread_A'] - (low_scale-1)*.248
    ceiling = min(low_scale * prior['minimum_indicated_at_rating_A'], .288 - near_underread)
    healthy = high_scale * prior['highest_healthy_A']
    fast = high_scale * prior['highest_healthy_fast_A']
    assert fast < .450
    trials = []
    for threshold_mA in range(271, 277):
        limit = threshold_mA / 1000
        reference = next(row for row in prior['candidates'] if row['threshold_A'] >= limit/low_scale)
        timing = reference['tightest_timing']
        margin = min(limit - healthy, ceiling - limit)
        trials.append(dict(threshold_A=limit, bounded_by_old_threshold_A=reference['threshold_A'],
                           healthy_margin_A=limit-healthy, overload_margin_A=ceiling-limit,
                           minimum_margin_A=margin, isolation_margin_s=timing['cut_margin_s'],
                           eligible=margin > 0 and timing['cut_margin_s'] > 0))
    chosen = max((r for r in trials if r['eligible']), key=lambda r: r['minimum_margin_A'])
    # Calibrate after soldering. Initial tolerance and soldering shift are in
    # the fitted scale. Include subsequent shunt drift and the complete residual
    # instrumentation allocation (including the calibration reference).
    existing = gain_range(.010 + .0005/.100, 35e-6*75, .002)
    alternate = gain_range(.010 + .0005/.100, 15e-6*75, .002)
    for lo, hi in (existing, alternate):
        assert lo >= 1-gain and hi <= 1+gain
    assert chosen['threshold_A'] == .275
    result = dict(checkpoint='CB-349', hardware_verified=False,
                  input_sha256={p.name: sha256(p.read_bytes()).hexdigest()
                                for p in (path, SIM/'winding-sensor-margin.json')},
                  gain_target=gain, offset_target_V=offset, electronics_residual_allocation=.002,
                  retained_shunt='WSK2512R1000BEA', alternate_shunt='Y14870R10000B9R',
                  fitted_channel_gain_interval=dict(existing=existing, alternate=alternate),
                  prior_gain=old_gain, prior_offset_V=old_offset, high_scale=high_scale, low_scale=low_scale,
                  highest_healthy_bound_A=healthy, fast_bound_A=fast,
                  slow_overload_ceiling_A=ceiling, near_underread_bound_A=near_underread,
                  trials=trials, selected=chosen,
                  sources=['https://www.vishay.com/docs/30108/wsk2512.pdf',
                           'https://www.ti.com/lit/ds/symlink/ads131m04.pdf',
                           'https://vpgfoilresistors.com/products/current-sense-resistors/csm2512/datasheet',
                           'https://www.digikey.com/en/products/detail/vpg-foil-resistors/Y14870R10000B9R/4229257'],
                  scope='Analytic envelope for the same CB-346 coupled waveform and same 0.100-ohm '
                        'shunt. Gain includes the warmed calibrated signal path, aging and a 75 C temperature excursion. '
                        'Offset is total input-referred, including noise allowance. The tighter limits are prototype '
                        'acceptance requirements. Relies on nonnegative coefficients in the current squared filters. '
                        'No new SPICE runs or physical calibration are implied. The raw analog precharge channels '
                        'retain their independent CB-321 tolerance budget; digital calibration cannot correct them.')
    (SIM / 'winding-calibration.json').write_text(json.dumps(result, indent=1, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
