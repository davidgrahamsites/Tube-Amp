"""Check a floating UV detector against both the healthy rail and discharge deadline."""

from hashlib import sha256
from itertools import product
import json
from math import exp, log
from pathlib import Path


def threshold_corners():
    # TPS3760A012DYYR: Section 7.5, 0.8 V option, 2% hysteresis setting.
    # Bound SENSE current in both directions. Each resistor has a total
    # installed allowance of ±0.1%. The two series top parts share the
    # same extrema at the worst divider ratio.
    for top_error, bottom_error, reference, hysteresis, sense_current in product(
        (0.999, 1.001), (0.999, 1.001), (0.792, 0.808),
        (0.005, 0.035), (-100e-9, 100e-9),
    ):
        top = (191e3 + 1.50e3) * top_error
        bottom = 10e3 * bottom_error
        gain = 1 + top / bottom
        yield dict(
            top_ohm=top, bottom_ohm=bottom, reference_V=reference,
            hysteresis_fraction=hysteresis, sense_A=sense_current,
            trip_V=gain * reference + sense_current * top,
            release_V=gain * reference * (1 + hysteresis) + sense_current * top,
            rail_at_20pct_overdrive_V=gain * reference * 0.8 + sense_current * top,
        )


def main():
    root = Path(__file__).resolve().parents[2]
    flyback = root / 'aux-supply/results/return-flyback-rohm.json'
    loss = root / 'simulation/return-island-loss.json'
    healthy_min, healthy_max = json.loads(flyback.read_text())['receiver_range_V']
    evidence = json.loads(loss.read_text())
    budget = evidence['assumptions']
    cap = min(row['output_F'] for row in evidence['rows'])
    # Keep CB-412's installed preload and the full 0.5 mA auxiliary allowance.
    load = budget['constant_A']
    resistor = budget['preload_ohm']
    deadline = budget['total_to_command_us'] * 1e-6
    rows = list(threshold_corners())
    late = min(rows, key=lambda row: row['trip_V'])
    latest_release = max(row['release_V'] for row in rows)
    fall = late['trip_V']
    timed = late['rail_at_20pct_overdrive_V']
    offset = load * resistor
    def remaining(t):
        return (fall + offset) * exp(-t / (resistor * cap)) - offset
    def elapsed(target):
        return resistor * cap * log((fall + offset) / (target + offset))

    ratio = 1 + late['top_ohm'] / late['bottom_ohm']
    sense_slew = (fall / resistor + load) / cap / ratio * 1e-6
    report = dict(
        checkpoint='CB-413', hardware_verified=False, candidate='TPS3760A012DYYR',
        source='https://www.ti.com/lit/ds/symlink/tps3760.pdf',
        source_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in (flyback, loss, Path(__file__))},
        assumptions=dict(top_ohm=[191e3, 1.50e3], bottom_ohm=10e3, resistor_allowance_fraction=0.001,
                         cap_F=cap, preload_ohm=resistor, total_active_A=load, trial_deadline_s=deadline,
                         capacitor_effective_min_F=cap, lower_endpoint_for_future_test_V=15.75),
        corners=rows, healthy_range_V=[healthy_min, healthy_max],
        required_original_trip_minus_low_healthy_V=budget['trial_latest_trip_V'] - healthy_min,
        trip_range_V=[fall, max(row['trip_V'] for row in rows)],
        release_range_V=[min(row['release_V'] for row in rows), latest_release],
        minimum_arm_margin_V=healthy_min - latest_release,
        lowest_rail_after_trial_deadline_V=remaining(deadline),
        trial_remaining_to_15p75_s=elapsed(15.75),
        late_corner_sense_slew_V_per_us=sense_slew,
        late_corner_overdrive_20pct_rail_V=timed, time_to_20pct_overdrive_s=elapsed(timed),
        max_additional_divider_plus_sensor_A=healthy_max/(202.5e3*.999)+100e-9+2.6e-6,
        published_sense_slew_V_per_us=1., published_overdrive_fraction=0.20,
        published_max_sense_delay_at_test_s=17e-6,
        scope='DC tolerance and analytic discharge. No receiver simulation below the CB-406 lower endpoint. No measured optocoupler, comparator or end-to-end delay. The delay limit uses a different stimulus.',
    )
    output = flyback.with_name('return-island-threshold.json')
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
