"""Compare two timing resistors with the same accepted-edge faults as CB-430."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from check_return_false_echo import expiry_us

RESULTS = Path(__file__).resolve().parents[1] / "results"


def test_pair(clock_kohm, timer_kohm):
    rows = []
    for rc, osc, jitter, rt, timer in product(
        (0.999, 1.001), (0.97, 1.03), (0.99, 1.01), (0.999, 1.001), (0.956, 1.044)
    ):
        # LTC6900I divide by 100, LTC6993-2 DIVCODE 1 and CB-428 tolerances.
        period = clock_kohm * 0.5 * rc / osc * jitter
        width = 8 * timer_kohm / 50 * rt * timer
        path = 0.35  # two 175 ns propagation allowances at the original logic/load conditions
        row = dict(
            period_us=period,
            width_us=width,
            healthy_margin_us=width - period - path,
            half_cycle_min_us=0.49 * period - path,
            frequency_hz=1e6 / period,
            # Upper bounds use an edge arbitrarily close to expiry on each retrigger.
            upper_request_us=[path + (n + 1) * width for n in range(4)],
        )
        for n in range(4):
            for interval in (period, width - 0.1):
                edges = [path + k * interval for k in range(1, n + 1)]
                result = expiry_us(path, width, edges)
                if result > row["upper_request_us"][n] + 1e-10:
                    raise ValueError("Bound missed edge sequence")
        rows.append(row)
    maxima = [max(row["upper_request_us"][n] for row in rows) for n in range(4)]
    return dict(
        clock_R_kohm=clock_kohm,
        timer_R_kohm=timer_kohm,
        rows=rows,
        maximum_request_us=maxima,
        healthy_margin_us=min(row["healthy_margin_us"] for row in rows),
        minimum_half_cycle_us=min(row["half_cycle_min_us"] for row in rows),
        max_clock_Hz=max(row["frequency_hz"] for row in rows),
        margin_for_detector_and_other_prelink_delays_us=[100 - x for x in maxima],
    )


def main():
    reference = RESULTS / "return-ready-link.json"
    failure = RESULTS / "return-false-echo.json"
    prior = json.loads(reference.read_text())
    before = test_pair(63.2, 324)
    after = test_pair(43.2, 165)
    for expected, control in zip(prior["timing_corners"], before["rows"], strict=True):
        for a, b in [
            ("period_us", "period_us"),
            ("timer_us", "width_us"),
            ("healthy_margin_us", "healthy_margin_us"),
        ]:
            assert abs(expected[a] - control[b]) < 1e-9
    old = json.loads(failure.read_text())
    for case in old["case_groups"]:
        n = case["false_edges"]
        assert (
            abs(
                case["worst_near_expiry_us"]
                - (before["maximum_request_us"][n] - 0.1 * n)
            )
            < 1e-9
        )
    assert after["healthy_margin_us"] > 0 and after["minimum_half_cycle_us"] > 0.25
    assert (
        after["max_clock_Hz"] <= 50000
    )  # same echo-capacitance current allocation as CB-428
    assert after["maximum_request_us"][2] < 100 < after["maximum_request_us"][3]
    source_paths = [
        Path(__file__),
        Path(__file__).with_name("check_return_false_echo.py"),
        reference,
        failure,
    ]
    result = dict(
        checkpoint="CB-431",
        hardware_verified=False,
        old=before,
        trial=after,
        sources_sha256={
            p.name: sha256(p.read_bytes()).hexdigest() for p in source_paths
        },
        datasheets=[
            "https://www.analog.com/media/en/technical-documentation/data-sheets/6900fa.pdf",
            "https://www.analog.com/media/en/technical-documentation/data-sheets/69931234fc.pdf",
            "https://www.ti.com/lit/ds/symlink/iso7041.pdf",
        ],
        scope="From the last valid source edge, with up to 0.35 µs in flight. An upper bound for N accepted extra pulses is (N+1) times the timer width plus the in-flight allowance. Pulses after expiry do not clear the latch. Real detector delay, false pulse count, receiver power validity, clock startup, gate motion and hardware are unverified.",
    )
    (RESULTS / "return-retimed-echo.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    print({k: v for k, v in after.items() if k != "rows"})


if __name__ == "__main__":
    main()
