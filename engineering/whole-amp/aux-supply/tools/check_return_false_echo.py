"""CB-430. Test whether a retriggerable mute timer tolerates late clock edges."""

import hashlib
import json
import math
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"


def expiry_us(last_edge, width, false_edges):
    expiry = last_edge + width
    for edge in sorted(false_edges):
        # Once expired, the existing mute latch prevents an edge from rearming it.
        if edge >= expiry:
            break
        if edge > last_edge:
            expiry = edge + width
    return expiry


def main():
    ready_path = RESULTS / "return-ready-link.json"
    sense_path = RESULTS / "return-island-threshold.json"
    ready = json.loads(ready_path.read_text())
    sense = json.loads(sense_path.read_text())
    deadline = sense["assumptions"]["trial_deadline_s"] * 1e6
    window = sense["trial_remaining_to_15p75_s"] * 1e6
    rows = []
    for edge_count in (0, 1, 2):
        for index, corner in enumerate(ready["timing_corners"]):
            width = corner["timer_us"]
            inflight = corner["mute_request_after_last_inflight_us"] - width
            # Delay deliberately injected at the watchdog input, from the
            # preceding accepted edge. No brownout waveform is assumed.
            patterns = (
                ("one clock period", "100 ns before timer expiry")
                if edge_count
                else ("no injected edges",)
            )
            for spacing in patterns:
                interval = (
                    (
                        corner["period_us"]
                        if spacing == "one clock period"
                        else width - 0.1
                    )
                    if edge_count
                    else 0.0
                )
                edges = [inflight + k * interval for k in range(1, edge_count + 1)]
                request = expiry_us(inflight, width, edges)
                rows.append(
                    dict(
                        false_edges=edge_count,
                        corner=index,
                        spacing=spacing,
                        interval_us=interval,
                        last_valid_edge_us=inflight,
                        timer_us=width,
                        request_us=request,
                        meets_command=request <= deadline,
                    )
                )
    cases = []
    for n in (0, 1, 2):
        runs = [r for r in rows if r["false_edges"] == n]
        cases.append(
            dict(
                false_edges=n,
                range_us=[
                    min(r["request_us"] for r in runs),
                    max(r["request_us"] for r in runs),
                ],
                cases=len(runs),
                passed=sum(r["meets_command"] for r in runs),
                worst_clock_spaced_us=max(
                    r["request_us"]
                    for r in runs
                    if not n or r["spacing"] == "one clock period"
                ),
                worst_near_expiry_us=max(
                    r["request_us"]
                    for r in runs
                    if not n or r["spacing"] == "100 ns before timer expiry"
                ),
            )
        )
    no_false = cases[0]["range_us"][1]
    threshold = min(sense["corners"], key=lambda c: c["trip_V"])
    a = sense["assumptions"]
    r = a["preload_ohm"]
    c = a["cap_F"]
    load = a["total_active_A"]
    ratio = 1 + threshold["top_ohm"] / threshold["bottom_ohm"]
    sensor_budget = deadline - no_false
    sense_drop = (
        -(threshold["trip_V"] + r * load)
        * math.expm1(-sensor_budget * 1e-6 / (r * c))
        / ratio
    )
    latest_false = deadline - max(r["timer_us"] for r in rows)
    report = dict(
        checkpoint="CB-430",
        hardware_verified=False,
        source_sha256={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__), ready_path, sense_path)
        },
        timer_corners=len(ready["timing_corners"]),
        spacing_families=2,
        deadline_us=deadline,
        lower_rail_window_us=window,
        assumed_sensor_delay_us=0,
        physical_gate_actuation_included=False,
        case_groups=cases,
        no_extra_sensor_and_pre_echo_budget_us=sensor_budget,
        combined_pre_echo_and_post_command_budget_to_lower_rail_us=window - no_false,
        additional_time_after_a_100us_command_us=window - deadline,
        sense_drop_at_remaining_command_budget_mV=1000 * sense_drop,
        latest_accepted_watchdog_input_edge_at_widest_timer_us=latest_false,
        late_rail_slew_at_SENSE_uV_per_us=1e6
        * sense["late_corner_sense_slew_V_per_us"],
        maximum_ti_delay_test_us=1e6 * sense["published_max_sense_delay_at_test_s"],
        ti_source=sense["source"],
        rows=rows,
        scope="Elapsed time starts at the assumed latest undervoltage threshold crossing. Detector delay is zero for injected cases. Both logic rails are valid. Each injected rising edge is assumed to be accepted at the watchdog input. After expiry the latch prevents automatic rearm. No actual brownout pulses, detector response or gate movement are measured.",
    )
    assert math.isclose(no_false, ready["worst_watchdog_request_us"], abs_tol=1e-8)
    assert cases[0]["passed"] == cases[0]["cases"] and all(
        group["passed"] < group["cases"] for group in cases[1:]
    )
    assert expiry_us(0, 50, [51, 60, 90]) == 50
    assert expiry_us(0, 50, [49, 98]) == 148
    (RESULTS / "return-false-echo.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ("rows", "source_sha256", "scope", "ti_source")
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
