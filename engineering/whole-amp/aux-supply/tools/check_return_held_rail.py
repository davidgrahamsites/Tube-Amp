"""CB-407. Charge a local supply, interrupt its sources and test mute permission."""

import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from held_return_models import LIBRARIES, MODULE, measure_boundary, prepare

CASES = ("raw only", "unheld only", "common fast", "common slow")


def bounds(top, rising, falling, accuracy, pin_A):
    # Independently opposed installed 0.1% resistor endpoints and input leakage.
    tol = 0.001
    lo = falling * (1 - accuracy) * (
        1 + top * (1 - tol) / (10000 * (1 + tol))
    ) - pin_A * top * (1 + tol)
    hi = rising * (1 + accuracy) * (
        1 + top * (1 + tol) / (10000 * (1 - tol))
    ) + pin_A * top * (1 + tol)
    return dict(min_falling_V=lo, max_rising_V=hi)


THRESHOLDS = (
    bounds(27400, 1.194, 1.188, 0.01, 15e-9),
    bounds(30600, 1.194, 1.188, 0.01, 15e-9),
    bounds(158000, 0.405 * 1.03, 0.405, 0.02, 25e-9),
)
RISE = tuple(v["max_rising_V"] for v in THRESHOLDS)
FALL = tuple(v["min_falling_V"] for v in THRESHOLDS)


def source_fraction(t, interrupted, fall):
    if t < 0.002:
        return max(0.0, (t - 0.001) / 0.001)
    if not interrupted or t < 0.250:
        return 1.0
    if t < 0.410:
        return max(0.0, 1.0 - (t - 0.250) / fall)
    return min(1.0, (t - 0.410) / 0.001)


@dataclass(frozen=True)
class HeldRail:
    upper_ohm: float = 30600.0
    storage_upper_ohm: float = 158000.0
    output_F: float = 10e-6
    output_esr_ohm: float = 0.1
    capacitor_leak_A: float = 0.0
    enable_from_input: bool = False
    dropout_V: float = 0.8
    ground_A: float = 15e-6
    reverse_diode: bool = False
    raw_V: float = 16.0


def trajectory(
    case,
    load,
    regulated,
    step,
    reservoir,
    pullup=5100.0,
    release=0.028,
    *,
    rail=HeldRail(),
):
    """Forward integration of capacitor charge and a hysteretic latch."""
    raw_loss = case in ("raw only", "common fast", "common slow")
    logic_loss = case in ("unheld only", "common fast", "common slow")
    if case not in (*CASES, "pass open"):
        raise ValueError(case)
    held_sense = bounds(rail.upper_ohm, 1.194, 1.188, 0.01, 15e-9)
    head_sense = bounds(rail.storage_upper_ohm, 0.405 * 1.03, 0.405, 0.02, 25e-9)
    rises = (RISE[0], held_sense["max_rising_V"], head_sense["max_rising_V"])
    falls = (FALL[0], held_sense["min_falling_V"], head_sense["min_falling_V"])
    source_fall = 0.020 if case == "common slow" else 1e-6
    cap = output = enable = stored = held = 0.0
    enabled = permission = run = False
    sense_good = [False] * 3
    healthy_time = bad_time = 0.0
    trip = trip_held = trip_stored = None
    fault_latched = True
    worst_ready_current = 0.0
    maximum = input_current = 0.0
    samples = {}
    arm_edges = {round(t / step) for t in (0.003, 0.200, 0.625)}
    sample_times = {
        round(t / step): key
        for t, key in (
            (0.004, "cold"),
            (0.194, "ready"),
            (0.249, "playing"),
            (0.619, "restored"),
            (0.634, "fresh_arm"),
        )
    }
    for n in range(round(0.635 / step)):
        t = n * step
        raw = rail.raw_V * source_fraction(t, raw_loss, source_fall)
        unheld = 4.75 * source_fraction(t, logic_loss, source_fall)
        charge = max(0.0, (raw - 1.0 - stored) / 828.2)
        reverse = 0.0005 if stored > raw else 0.0
        # 1 ohm and 0.1 ohm capacitor ESR. Current is limited to forward flow.
        if rail.enable_from_input:
            if stored >= 2.9:
                enabled = True
            elif stored <= 2.7:
                enabled = False
        elif enable >= 0.9:
            enabled = True
        elif enable <= 0.85:
            enabled = False
        ipass = (
            min(0.150, max(0.0, 1.5 * (min(regulated, stored - rail.dropout_V) - held)))
            if enabled
            else 0.0
        )
        local_fault = case == "pass open" and 0.250 <= t < 0.410
        if local_fault:
            ipass = 0.0
        if rail.reverse_diode:
            # Trial internal reverse path. It can transfer output charge back
            # into the input reservoir as that reservoir discharges.
            ipass -= max(0.0, (held - stored - 0.3) / 10.0)
        itop = 0.0 if rail.enable_from_input else (stored - enable) / 100000.0
        demand = (
            load * max(0.0, min(1.0, held))
            + held / (rail.upper_ohm + 10000.0)
            + 0.000015
        )
        if not permission:
            demand += held / pullup
        demand += rail.capacitor_leak_A * max(0.0, min(1.0, held))
        if local_fault:
            # The 12 mA late-trip stress includes all output loads and leakage.
            demand = 0.012 * max(0.0, min(1.0, held))
        icap = (
            charge
            - reverse
            - ipass
            - itop
            - stored / (rail.storage_upper_ohm + 10000.0)
            - rail.ground_A
        )
        iout = ipass - demand
        cap = max(0.0, cap + step * icap / reservoir)
        output = max(0.0, output + step * iout / rail.output_F)
        enable = max(0.0, enable + step * (itop - enable / 15000.0) / 1e-6)
        stored = max(0.0, cap + icap)
        held = max(0.0, output + rail.output_esr_ohm * iout)
        for i, v in enumerate((unheld, held, stored)):
            if v < falls[i]:
                sense_good[i] = False
            elif v >= rises[i]:
                sense_good[i] = True
        if all(sense_good):
            bad_time = 0.0
            healthy_time += step
            if healthy_time >= release:
                permission = True
        else:
            healthy_time = 0.0
            bad_time += step
            if bad_time >= 0.000100:
                permission = False
        if run and not permission and trip is None:
            trip, trip_held, trip_stored = t, held, stored
        if not permission:
            run = False
        elif n in arm_edges:
            run = True
        if 0.300 <= t < 0.624 and run:
            fault_latched = False
        if 0.400 < t < 0.410 and case == "unheld only":
            worst_ready_current = max(worst_ready_current, charge)
        maximum = max(maximum, held)
        if n in sample_times:
            samples[sample_times[n]] = dict(
                run=run,
                permit=permission,
                held_V=held,
                stored_V=stored,
                raw_A=charge,
                en_V=stored if rail.enable_from_input else enable,
            )
        if 0.240 < t < 0.250:
            input_current = max(input_current, charge)
    tail = trip_held - 0.012 * 300e-9 / rail.output_F if trip is not None else None
    checks = dict(
        cold_inhibit=not samples["cold"]["run"],
        start_ready=samples["ready"]["permit"],
        initial_arm=samples["playing"]["run"],
        trip_during_fault=trip is not None and 0.25 <= trip < 0.41,
        held_valid=tail is not None and tail >= 4.75,
        upper_limit=maximum <= 5.25,
        latched=fault_latched,
        recovered=samples["restored"]["permit"],
        fresh_arm=samples["fresh_arm"]["run"],
        run_feed=input_current <= 0.010,
    )
    return dict(
        case=case,
        load_A=load,
        regulated_endpoint_V=regulated,
        step_s=step,
        storage_F=reservoir,
        pullup_ohm=pullup,
        release_s=release,
        max_muted_raw_A=worst_ready_current,
        samples=samples,
        from_fault_to_clear_s=None if trip is None else trip - 0.250,
        held_at_clear_V=trip_held,
        stored_at_clear_V=trip_stored,
        lower_after_mute_V=tail,
        max_held_V=maximum,
        max_run_raw_A=input_current,
        criteria=checks,
        passed=all(checks.values()),
    )


def compare_steps(inputs):
    case, load, regulated, pullup = inputs
    fine = trajectory(case, load, regulated, 2.5e-6, 33e-6, pullup)
    coarse = trajectory(case, load, regulated, 5e-6, 33e-6, pullup)
    differences = {}
    for key, limit in (
        ("from_fault_to_clear_s", 12e-6),
        ("lower_after_mute_V", 0.010),
        ("max_run_raw_A", 0.0001),
    ):
        a, b = fine[key], coarse[key]
        differences[key] = None if a is None or b is None else abs(a - b)
        if differences[key] is None or differences[key] > limit:
            fine["passed"] = False
    fine["coarse_step_criteria"] = coarse["criteria"]
    fine["step_differences"] = differences
    fine["passed"] = fine["passed"] and coarse["passed"]
    return fine


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("ldo", "level", "headroom"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    with TemporaryDirectory() as folder:
        models = prepare((args.ldo, args.level, args.headroom), Path(folder))
        with ThreadPoolExecutor(max_workers=4) as pool:
            names = ("ldo", "unheld", "held", "store", "pullup recovery")
            controls = dict(
                zip(
                    names,
                    pool.map(lambda n: measure_boundary(models, n), names),
                    strict=True,
                )
            )
    regulator = controls["ldo"]
    assert (
        abs(regulator["draw"] - 0.009) < 0.0001 and 4.95 < regulator["outathead"] < 5.05
    )
    assert 3.6 < regulator["outend"] < 3.8
    for i, name in enumerate(("unheld", "held", "store")):
        control = controls[name]
        assert (
            control["ready"] > 4.9
            and control["reset"] < 0.15
            and 0.035 < control["trip"] < 0.036
        )
        assert FALL[i] < control["source"] < RISE[i]
    edge = controls["pullup recovery"]
    assert (
        edge["low"] < 0.15
        and edge["ready"] > 4.7
        and 0.0 < edge["release"] - 0.036 < 0.0008
    )
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = product((5100.0, 39000.0), CASES, (0.007, 0.009), (4.95, 5.05))
        jobs = ((case, amps, volts, ohms) for ohms, case, amps, volts in jobs)
        rows = []
        for row in pool.map(compare_steps, jobs):
            rows.append(row)
            print(
                f"{len(rows)}/32 complete, {sum(r['passed'] for r in rows)} passed",
                flush=True,
            )
    slow = trajectory("raw only", 0.009, 4.95, 2.5e-6, 56.4e-6, 39000.0)
    early = trajectory("unheld only", 0.009, 4.95, 2.5e-6, 33e-6, 39000.0, 0.012)
    out = dict(
        checkpoint="CB-407",
        hardware_verified=False,
        model_sha256={k: v[0] for k, v in LIBRARIES.items()},
        model_urls={
            k: "https://www.ti.com/lit/zip/" + v[1] for k, v in LIBRARIES.items()
        },
        source_sha256={
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__), Path(__file__).with_name("held_return_models.py"))
        },
        earlier_full_startup=dict(
            completed=False, observation_s=0.00696996, held_V=0.76688, run=0
        ),
        threshold_bounds=dict(
            zip(("unheld", "held", "storage"), THRESHOLDS, strict=True)
        ),
        model_controls=controls,
        initial_rows=rows[:16],
        rows=rows[16:],
        high_storage_control=slow,
        early_release_control=early,
        assumptions="16 V source, 1 V forward drop, 828.2 ohms, 0.5 mA reverse leakage. Pass-element dropout 0.8 V, limit 150 mA, transconductance 1.5 S. Hysteretic enable with 100k/15k/1uF network, no credit for EN pullup. Only 4.95 and 5.05 V regulation endpoints tested. 100 us assumed maximum trip delay in this screen, 28 ms release, ideal edge-sensitive latch, 12 mA tail for 300 ns. The 1 us source edges are represented as an abrupt event to step resolution. Separate TI model checks confirm nominal transfer only.",
    )
    (MODULE / "results/return-held-rail.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
