"""CB-431. Test a centrally powered analog monitor as an alternative to the clock link."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
from tempfile import gettempdir
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
AMP = HERE.parents[1]
RESULTS = HERE.parent / "results"
SIM = AMP / "simulation"


def bounds():
    # Installed divider tolerance and central window tolerance are design allocations.
    # Allow the entire 165 C span for box-method drift from the 25 C specifications.
    # The offset and nonlinearity are referred to the input. Bias allowance covers
    # the specified average input current and half the differential offset current.
    corner_fits = []
    for rt, rb, rin, gain_sign, offset_sign in product(
        (0.999, 1.001), (0.999, 1.001), (1e8, math.inf), (-1, 1), (-1, 1)
    ):
        bottom = 1 / (1 / (10000 * rb) + 1 / rin)
        top = 200000 * rt
        ratio = bottom / (top + bottom)
        rth = top * ratio
        gain = 2 * (1 + gain_sign * (0.002 + 165 * 45e-6))
        offset = offset_sign * (0.3e-3 + 165 * 4e-6 + 0.0004 + 15e-9 * rth)
        corner_fits.append((ratio, gain, offset))
    low, high = 1.55, 2.10

    def output(voltage):
        return [g * (a * voltage + b) for a, g, b in corner_fits]

    reference = json.loads((RESULTS / "return-island-threshold.json").read_text())
    healthy_min = reference["healthy_range_V"][0]
    peak = json.loads((RESULTS / "return-ready-link.json").read_text())["supply_peak_V"]
    endpoint = reference["assumptions"]["lower_endpoint_for_future_test_V"]
    trips = [
        (low * error / g - b) / a for a, g, b in corner_fits for error in (0.995, 1.005)
    ]
    A = reference["assumptions"]
    hold = (
        1e6
        * A["preload_ohm"]
        * A["cap_F"]
        * math.log(
            (min(trips) + A["total_active_A"] * A["preload_ohm"])
            / (endpoint + A["total_active_A"] * A["preload_ohm"])
        )
    )
    max_divider = peak / (200000 * 0.999 + 1 / (1 / (10000 * 0.999) + 1 / 1e8)) + 15e-9
    max_pin = peak * max(a for a, g, b in corner_fits) + 15e-9 * 10000
    return dict(
        corners=len(corner_fits),
        healthy_min_V=healthy_min,
        transient_peak_V=peak,
        lower_endpoint_V=endpoint,
        magnitude_at_low_healthy_min_V=min(output(healthy_min)),
        magnitude_at_rail_peak_max_V=max(output(peak)),
        magnitude_at_lower_endpoint_max_V=max(output(endpoint)),
        low_threshold_V=low,
        upper_threshold_V=high,
        threshold_allowance=0.005,
        late_and_early_low_trip_V=[min(trips), max(trips)],
        time_from_latest_low_trip_to_lower_endpoint_us=hold,
        healthy_floor_margin_V=min(output(healthy_min)) - low * 1.005,
        upper_healthy_margin_V=high * 0.995 - max(output(peak)),
        fault_at_lower_endpoint_margin_V=low * 0.995 - max(output(endpoint)),
        internal_failsafe_reject_margin_V=2.5 - high * 1.005,
        max_floating_divider_A=max_divider,
        max_input_magnitude_V=max_pin,
        powered_window_pass=all(
            [
                min(output(healthy_min)) > low * 1.005,
                max(output(peak)) < high * 0.995,
                max(output(endpoint)) < low * 0.995,
                2.5 > high * 1.005,
                max_pin < 1,
                max_divider < 0.0005,
            ]
        ),
    )


def worker_job(args):
    from replay_return_analog_monitor import audio_case, supply_case

    config = json.loads(args.row)
    return (
        supply_case(**config)
        if "index" in config
        else audio_case(args.models, **config)
    )


def run_job(task):
    config, model_paths = task
    params = [sys.executable, str(Path(__file__).resolve()), "--row"]
    # The most expensive run is a 5 ns switching replay. Retain each
    # completed numerical result independently until the receipt is assembled.
    sources = [
        *sorted(HERE.glob("*.py")),
        *sorted((AMP / "tools").glob("*.py")),
        Path(__file__),
    ]
    sources.extend(
        [
            RESULTS / "return-hold-charger.json",
            RESULTS / "return-protection-margin.json",
            SIM / "return-pedal-pwm.json",
            SIM / "return-equalizer-trim.json",
            *map(Path, model_paths),
        ]
    )
    fingerprint = sha256(json.dumps(config, sort_keys=True).encode())
    for source in sources:
        fingerprint.update(sha256(source.read_bytes()).digest())
    cache = Path(gettempdir()) / "renegade-cb431-rows"
    cache.mkdir(exist_ok=True)
    stem = "-".join(str(v) for v in config.values())
    target = cache / (stem + ".json")
    if target.is_file():
        saved = json.loads(target.read_text())
        if saved["fingerprint"] == fingerprint.hexdigest():
            return saved["result"]
    failures = []
    for precision in ("standard", "refined", "tight") if "index" in config else (None,):
        cfg = dict(config)
        if precision:
            cfg["precision"] = precision
        try:
            p = subprocess.run(
                params
                + [json.dumps(cfg)]
                + (["--models", *model_paths] if model_paths else []),
                capture_output=True,
                text=True,
                timeout=1200 if precision is None else 90,
                check=True,
            )
            result = json.loads(p.stdout.strip().splitlines()[-1])
            if failures:
                result["earlier_attempts"] = failures
            temp = target.with_suffix(".tmp")
            temp.write_text(
                json.dumps(
                    dict(fingerprint=fingerprint.hexdigest(), result=result),
                    allow_nan=False,
                )
            )
            temp.replace(target)
            print(config, flush=True)
            return result
        except subprocess.TimeoutExpired:
            failures.append("timeout at " + str(precision))
        except (subprocess.CalledProcessError, ValueError, IndexError) as exc:
            failures.append(str(getattr(exc, "stderr", exc))[-600:])
    raise RuntimeError((config, failures))


def main(args):
    supply = json.loads((RESULTS / "return-hold-charger.json").read_text())["groups"][
        "running"
    ]
    limits = sorted(
        {
            min(range(len(supply)), key=lambda i: supply[i]["U5_min_V"]),
            min(range(len(supply)), key=lambda i: supply[i]["U4_min_V"]),
            max(
                range(len(supply)), key=lambda i: max(supply[i]["junction_C"].values())
            ),
        }
    )
    power_jobs = [
        (dict(index=i, current_each=amps, method=method), [])
        for i, amps, method in product(limits, (0, 0.0285, 0.041), ("gear", "trap"))
    ]
    audio_jobs = [
        (dict(extra_pf=cap, step_ns=step), args.models)
        for cap, step in product((4.5, 9.0), (5, 10))
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run_job, power_jobs + audio_jobs))
        power = results[: len(power_jobs)]
        audio_results = results[len(power_jobs) :]
    dc = bounds()
    response = []
    low, high = json.loads((SIM / "return-ready-capacitance.json").read_text())[
        "receiver_target_Vpk"
    ]
    for cap in (4.5, 9):
        pair = sorted(
            (r for r in audio_results if r["added_pF_per_island"] == cap),
            key=lambda r: r["max_step_ns"],
        )
        peaks = [r["fundamental_Vpk"]["fx_return"] for r in pair]
        response.append(
            dict(
                extra_pF=cap,
                peak_at_5_ns_V=peaks[0],
                peak_at_10_ns_V=peaks[1],
                step_delta_mV=abs(peaks[0] - peaks[1]) * 1000,
                passed=min(peaks) >= low
                and max(peaks) <= high
                and abs(peaks[0] - peaks[1]) < 0.001,
            )
        )
    for i, amps in product(limits, (0, 0.057, 0.082)):
        group = [
            r for r in power if r["index"] == i and abs(r["extra_U5_A"] - amps) < 1e-10
        ]
        assert (
            len(group) == 2 and abs(group[0]["U5_min_V"] - group[1]["U5_min_V"]) < 0.005
        )
    sources = [
        Path(__file__),
        HERE / "replay_return_analog_monitor.py",
        HERE / "check_return_protection_margin.py",
        HERE / "check_return_protection_feed.py",
        HERE / "check_return_hold_charger.py",
        AMP / "tools/check_return_ready_capacitance.py",
        SIM / "return-pedal-pwm.json",
        SIM / "return-ready-capacitance.json",
        RESULTS / "return-island-threshold.json",
        RESULTS / "return-ready-link.json",
        RESULTS / "return-hold-charger.json",
        Path(args.datasheet),
        *map(Path, args.models),
    ]
    receipt = dict(
        checkpoint="CB-431",
        hardware_verified=False,
        datasheet_url="https://www.ti.com/lit/ds/symlink/amc3330.pdf",
        sources_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in sources},
        dc=dc,
        reference_supply_indices=limits,
        power=power,
        audio_target_Vpk=[low, high],
        audio=audio_results,
        audio_comparison=response,
        limits="Gate bias relative to each switch source is negative. One monitor per domain, HLDO unloaded, separate high-side diagnostic code and a two-sided differential receiver. Central ±0.5% threshold is a design assumption. U5 comparisons retain the running CB-408 loads. 4.5 pF is typical barrier capacitance and 9 pF is a sensitivity case. DC/DC switching currents, sensor dynamics, comparator, latch, board parasitics, actual gate action and hardware are open.",
    )
    out = RESULTS / "return-analog-monitor.json"
    out.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(dc, response, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--row")
    parser.add_argument("--models", nargs=3)
    parser.add_argument("--datasheet")
    args = parser.parse_args()
    if args.row:
        print(json.dumps(worker_job(args), allow_nan=False))
    elif args.models and args.datasheet:
        main(args)
    else:
        parser.error("Supply the three CB-415 models and the AMC3330 data sheet.")
