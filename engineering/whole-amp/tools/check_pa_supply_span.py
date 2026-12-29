"""Audit the PA340 differential supply during interruption of the fault feed."""
from hashlib import sha256
import json
from math import expm1, log1p
from pathlib import Path

AMP = Path(__file__).resolve().parents[1]
SOURCE = AMP / 'effects-loop/common-buffer/results'


def read(stem):
    return json.loads((SOURCE / (stem + '.json')).read_text())


def run():
    resistance = read('feed-interruption-margin')['resistance_range_ohm'][0]
    capacitance = read('interruption-charge')['surviving_F']
    control = read('cutoff-capture-controls')['rows']
    raw, limit = 550., 350.
    rows, bounds = [], []
    for low in (0., -15., -15.7):
        for case in control:
            trip = case['limits']['trip']
            full, tail = case['full_ms'], case['tail_ms']
            effective_s = .001 * (full + .1 * tail)
            pin = trip - (raw - trip) * expm1(-effective_s / (resistance * capacitance))
            observed = case['metrics']['measured_peak_PA_V']
            if abs(pin - observed) > .002:
                raise ValueError('Charge integral and ngspice control disagree')
            rows.append(dict(lower_pin_V=low, full_ms=full, ten_percent_tail_ms=tail,
                             simulated_positive_peak_V=observed, analytic_positive_peak_V=pin,
                             differential_peak_V=observed-low, margin_to_absolute_max_V=limit-observed+low))
        remaining = limit + low - trip
        effective_ms = -1000 * resistance * capacitance * log1p(-remaining / (raw - trip))
        bounds.append(dict(lower_pin_V=low, positive_ceiling_V=limit+low,
                           remaining_charge_uC=1e6*remaining*capacitance,
                           full_current_time_to_limit_ms=effective_ms,
                           max_ten_percent_tail_after_2ms_ms=(effective_ms-2)/.1))
    return dict(checkpoint='CB-214', raw_V=raw, resistance_ohm=resistance, surviving_F=capacitance,
                trip_V=trip, absolute_maximum_span_V=limit, rows=rows, bounds=bounds,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                              (SOURCE/'feed-interruption-margin.json', SOURCE/'interruption-charge.json',
                               SOURCE/'cutoff-capture-controls.json')},
                physical_interruption_verified=False)


if __name__ == '__main__':
    result = run()
    (AMP / 'simulation/pa-supply-span.json').write_text(json.dumps(result, indent=2) + '\n')
