"""CB-412. Follow an independently discharging gate supply to the playing receiver."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from itertools import product
import json
from math import exp, log
from pathlib import Path
from tempfile import gettempdir

import numpy as np
from check_return_bridge_pulse import SIM
from check_return_bridge_waveform import change, sp
from check_return_playing_fault import window
from check_return_playing_matrix import DRIVE_VPK, PREFAULT_CYCLES
from return_playing_stimulus import fixture, playing_deck

PRELOAD = 33000.0
ACTIVE = 0.003  # 2.5 mA existing load plus 0.5 mA additional leakage/sense allowance
FALLING = 17.4  # Trial latest point at which each island reports loss of permission
PERMISSION_US = 100.0
HEALTHY = 18.55
EDGE_US = 0.050
LOWER = 17.06459405940594


def rail_voltage(relative_us, cap):
    return (FALLING + ACTIVE * PRELOAD) * exp(
        -relative_us * 1e-6 / (PRELOAD * cap)
    ) - ACTIVE * PRELOAD


def time_to_voltage(target, cap):
    return (
        PRELOAD
        * cap
        * log((FALLING + ACTIVE * PRELOAD) / (target + ACTIVE * PRELOAD))
        * 1e6
    )


def gate_source(failed, crossing, command, stop, cap, interlocked, name):
    # Interpolate the closed-form discharge every 10 us. Include the exact
    # threshold, command and final sample. The prehistory starts at HEALTHY.
    end = command if interlocked else stop
    times = sorted(set([0.0, crossing, end] + list(np.arange(10.0, end, 10.0))))
    points = [
        (t, -min(HEALTHY, rail_voltage(t - crossing, cap)) if failed else -HEALTHY)
        for t in times
    ]
    if interlocked:
        points.extend(((command + EDGE_US, 0.0), (stop, 0.0)))
    pairs = "\n+ ".join(
        " ".join(f"{t:.9f}u {v:.10f}" for t, v in points[i : i + 5])
        for i in range(0, len(points), 5)
    )
    return name + " PWL(" + pairs + ")"


def run_case(sic, diode, loss, phase, step, cap, interlocked):
    deck, crossing, stop, _ = playing_deck(
        fixture(sic, diode),
        phase,
        1,
        8.0,
        PERMISSION_US + 55.0,
        control=True,
        onset_cycles=PREFAULT_CYCLES,
        amplitude=DRIVE_VPK,
    )
    command = crossing + PERMISSION_US
    for suffix, island in (("", "first"), ("B20", "second")):
        name = f"Vctl13{suffix} cmd13{suffix} island13{suffix}"
        (line,) = [s for s in deck.splitlines() if s.startswith(name + " ")]
        deck = change(
            deck,
            line,
            gate_source(
                loss in (island, "both"),
                crossing,
                command,
                stop,
                cap,
                interlocked,
                name,
            ),
        )
    digest = sha256(deck.encode()).hexdigest()
    key = sha256((digest+str(step)).encode()+Path(__file__).read_bytes()+sic.read_bytes()+diode.read_bytes()).hexdigest()
    cache = Path(gettempdir())/"renegade-cb412"
    cache.mkdir(exist_ok=True)
    saved = cache/(key+".json")
    if saved.is_file():
        return json.loads(saved.read_text())
    sp.load(deck)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save v(fx_return) v(gate13) v(island13) v(gate13b20) v(island13b20)")
        sp.cmd(f"tran {step}n {stop:.12f}u 0 {step}n")
        t = np.asarray(sp.vector("time")) * 1e6
        if t[-1] < stop - 1e-6:
            raise RuntimeError((loss, phase, step, t[-1], sp.logs[-5:]))
        rx = np.asarray(sp.vector("v(fx_return)"))
        _, after = window(t, rx, command + 0.1, stop)
        _, prior = window(t, rx, crossing - 50.0, crossing)
        gates = {}
        for key, suffix in (("first", ""), ("second", "b20")):
            difference = np.asarray(sp.vector(f"v(gate13{suffix})")) - np.asarray(
                sp.vector(f"v(island13{suffix})")
            )
            gates[key] = dict(
                min_V=float(np.min(difference)), max_V=float(np.max(difference))
            )
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    row = dict(
        loss=loss,
        phase_deg=phase,
        step_ns=step,
        output_F=cap,
        interlock=interlocked,
        assumed_crossing_us=crossing,
        command_us=command,
        stop_us=stop,
        failed_rail_at_command_V=rail_voltage(PERMISSION_US, cap),
        receiver_before_peak_V=float(np.max(np.abs(prior))),
        receiver_after_peak_V=float(np.max(np.abs(after))),
        gate_source=gates,
        deck_sha256=digest,
    )
    saved.write_text(json.dumps(row,allow_nan=False))
    return row


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sic", type=Path)
    cli.add_argument("diode", type=Path)
    cli.add_argument("--pilot", action="store_true")
    args = cli.parse_args()
    if args.pilot:
        print(
            json.dumps(
                run_case(args.sic, args.diode, "first", 90, 10, 2.2e-6, True), indent=2
            )
        )
        return
    jobs = list(product(("first", "second", "both"), (90, 270), (10, 5)))
    rows = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        fs = {
            pool.submit(run_case, args.sic, args.diode, *job, 2.2e-6, True): job
            for job in jobs
        }
        for f in as_completed(fs):
            rows[fs[f]] = f.result()
            print(f"{len(rows)}/12 paired waveforms", flush=True)
        controls = list(
            pool.map(
                run_job,
                [
                    (args.sic, args.diode, "first", 90, 5, 2.2e-6, False),
                    (args.sic, args.diode, "first", 90, 5, 4.7e-6, True),
                ],
            )
        )
    checks = []
    for loss, phase in product(("first", "second", "both"), (90, 270)):
        a, b = rows[loss, phase, 10], rows[loss, phase, 5]
        residual = abs(a["receiver_after_peak_V"] - b["receiver_after_peak_V"])
        gate_delta = max(
            abs(a["gate_source"][k][m] - b["gate_source"][k][m])
            for k in ("first", "second")
            for m in ("min_V", "max_V")
        )
        criteria = dict(
            playing=min(r["receiver_before_peak_V"] for r in (a, b)) > 1.0,
            bias_at_command=min(r["failed_rail_at_command_V"] for r in (a, b)) >= LOWER,
            muted=max(r["receiver_after_peak_V"] for r in (a, b)) <= 1.0,
            gate_limits=all(
                -20 <= g["min_V"] <= g["max_V"] <= 3
                for r in (a, b)
                for g in r["gate_source"].values()
            ),
            step_agreement=residual < 0.010 and gate_delta < 0.05,
        )
        checks.append(
            dict(
                loss=loss,
                phase_deg=phase,
                criteria=criteria,
                passed=all(criteria.values()),
                residual_difference_V=residual,
                gate_extrema_difference_V=gate_delta,
            )
        )
    out = dict(
        checkpoint="CB-412",
        hardware_verified=False,
        source_sha256={
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in (
                args.sic,
                args.diode,
                Path(__file__),
                Path(__file__).with_name("return_playing_stimulus.py"),
                SIM.parent / "aux-supply/results/return-flyback-rohm.json",
            )
        },
        assumptions=dict(
            preload_ohm=PRELOAD,
            constant_A=ACTIVE,
            trial_latest_trip_V=FALLING,
            total_to_command_us=PERMISSION_US,
            command_edge_us=EDGE_US,
            healthy_V=HEALTHY,
            receiver_minimum_tested_bias_V=LOWER,
        ),
        times_to_lower_us={str(c): time_to_voltage(LOWER, c) for c in (2.2e-6, 4.7e-6)},
        rows=[rows[k] for k in jobs],
        checks=checks,
        controls=controls,
        scope="Independent secondary energy loss under a healthy playing bridge. Analytic reservoir discharges drive the two modeled JFET gates separately. Both gates receive an imposed mute 100 us after the first 17.4 V crossing. No local undervoltage sender, isolation propagation, converter energy after cutoff, hard short or hardware proof.",
    )
    (SIM / "return-island-loss.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )


def run_job(job):
    return run_case(*job)


if __name__ == "__main__":
    main()
