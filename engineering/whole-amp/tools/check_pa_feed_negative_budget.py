"""Bound the PA negative supply from hot low-line regulation and fault charge."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from math import expm1
from pathlib import Path

from check_pa_feed_window import AMP, evaluate


def main():
    sim = AMP / "simulation"
    span_path = sim / "pa-supply-span.json"
    control_path = sim / "pa-feed-window.json"
    span = json.loads(span_path.read_text())
    control = json.loads(control_path.read_text())
    raw, trip, cap = (span[k] for k in ("raw_V", "trip_V", "surviving_F"))
    absolute = span["absolute_maximum_span_V"]
    # The 10 ms interruption plus 5 ms at 10% current is the CB-105 late case.
    effective = .010 + .1 * .005
    choices = [470., 620., 680., 750.]
    jobs = [(340., ctr, cap * 1e6, 16.5, 2 * value * 1.025)
            for value, ctr in product(choices, (.4, 2.))]
    jobs += [(340., ctr, cap * 1e6, 16.5, span["resistance_ohm"]) for ctr in (.4, 2.)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(evaluate, jobs))
    for check in results[-2:]:
        ref, = [r for r in control["steps"] if r["CTR"] == check["CTR"] and r["feed_ohm"] == check["feed_ohm"]]
        assert abs(check["settled_min_V"] - ref["settled_min_V"]) < .002
    rows = []
    for value in choices:
        r_min = 2 * value * .975
        r_max = 2 * value * 1.025
        peak = trip - (raw - trip) * expm1(-effective / (r_min * cap))
        steps = [r for r in results if r["feed_ohm"] == r_max]
        assert len(steps) == 2 and all(abs(r["stop_s"] - 1.5) < 1e-8 for r in steps)
        rows.append(dict(each_series_resistor_ohm=value, minimum_total_ohm=r_min, maximum_total_ohm=r_max,
                         late_positive_pin_peak_V=peak, maximum_negative_magnitude_at_absolute_limit_V=absolute-peak,
                         minimum_loaded_positive_pin_V=min(r["settled_min_V"] for r in steps), loaded_cases=steps))
    reference, = [r for r in span["rows"] if r["lower_pin_V"]==0 and r["full_ms"]==10 and r["ten_percent_tail_ms"]==5]
    assert abs(rows[0]["late_positive_pin_peak_V"]-reference["simulated_positive_peak_V"]) < .002
    result = dict(checkpoint="CB-372", assumed_resistor_range_pct=2.5, effective_fault_time_s=effective,
                  rows=rows, controls=results[-2:], hardware_verified=False, layout_adopted=False,
                  scope="Candidate positive-feed range under CB-220 hot low-line load and CB-105 late interruption. "
                        "The remaining negative voltage is an absolute ceiling. Actual source regulation, "
                        "negative-rail reserve, direct pin short, receiver mute, resistor pulse ratings and tab insulation remain separate.",
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (span_path, control_path)})
    (sim/"pa-feed-negative-budget.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
