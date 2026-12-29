"""Compare the CB-498 heater divider with the two CB-482 cold starts through regulation."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import check_preamp_start_pass as startup

CONTROL = startup.SIM / "preamp-start-pass.json"
DIVIDER = startup.HD / "results/resistor-only-reference.json"
OUTPUT = startup.SIM / "heater-array-start.json"


def drawing_with_array(deck, arm_ohms):
    changes = {
        "R506 pre href 39k": f"R506 pre href {arm_ohms:.12g}",
        "R507 href 0 39k": f"R507 href 0 {arm_ohms:.12g}",
        "Cupref pre href 100n": None,
        "C505 href 0 100n": None,
    }
    lines = deck.splitlines()
    for original in changes:
        if lines.count(original) != 1:
            raise ValueError(f"Expected one CB-482 drawing line: {original}")
    return "\n".join(changes.get(line, line) for line in lines if changes.get(line, line) is not None) + "\n"


def readings(run, arm_ohms):
    stage, winding = run["pass"], run["winding"]
    monitor_peak = max(case["high"]["peak_A"] for case in winding["monitor_cases"])
    return {
        "capture_end_s": stage["complete_s"],
        "time_to_95pct_after_request_s": stage["first_at_95pct_programmed_s"],
        "final_B_PRE_V": stage["end_preamp_V"],
        "peak_B_PRE_V": stage["max_preamp_V"],
        "final_divider_mA": 1000 * stage["end_preamp_V"] / (2 * arm_ohms),
        "peak_true_winding_cycle_RMS_A": winding["true_window_max_A"],
        "highest_fast_monitor_A": monitor_peak,
        "charge_permission_at_request": winding["charge_conditions_passed"],
        "pass_stage_max_regulator_difference_V": stage["max_lm317_diff_V"],
    }


def compare(control, *, diode, source, candidate):
    original_install = startup.install
    def install_array(*args):
        deck = original_install(*args)
        if sha256(deck.encode()).hexdigest() != control["deck_sha256"]:
            raise ValueError("Original circuit differs from stored CB-482 control.")
        return drawing_with_array(deck, candidate["nominal_arm_ohm"])

    job = (source, diode, control["name"], control["mains_V"], control["original_series_bank"],
           tuple(control["threshold_V"]), control["source_ohm"], control["imposed_reference_delay_s"],
           control["mos_capacitance_factor"], control["capture_step_s"], control["pass"]["complete_s"])
    with patch.object(startup, "install", install_array):
        trial = startup.run(job)
    if "unresolved" in trial:
        raise RuntimeError(f'{control["name"]}: {trial["unresolved"]}')
    old = readings(control, 39000)
    new = readings(trial, candidate["nominal_arm_ohm"])
    settled = abs(new["final_B_PRE_V"] - 267.11) < 0.1 and new["time_to_95pct_after_request_s"] is not None
    return {
        "mains_V": trial["mains_V"], "request_s": startup.start.REQUEST,
        "control_deck_sha256": control["deck_sha256"], "trial_deck_sha256": trial["deck_sha256"],
        "CB482": old, "CB499": new,
        "reached_regulation_with_winding_monitor_below_450mA": bool(
            new["charge_permission_at_request"] and settled and new["highest_fast_monitor_A"] < 0.450
            and new["peak_true_winding_cycle_RMS_A"] < 0.450),
        "warmup_trace": [{"after_request_s": x["after_request_s"], "B_PRE_V": x["preamp_V"]}
                         for x in trial["pass"]["samples"]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("us1m", type=Path, help="Unmodified Diodes Inc. US1M SPICE text used in CB-482")
    diode = parser.parse_args().us1m.resolve()
    source = json.loads(startup.start.REFERENCE.read_text())
    candidate = json.loads(DIVIDER.read_text())["candidates"]["preferred_six_string_100k"]
    assert candidate["total_resistors"] == 24 and candidate["intentional_capacitors"] == 0
    controls = [r for r in json.loads(CONTROL.read_text())["runs"] if r["name"].endswith("to regulation")]
    if sorted(r["mains_V"] for r in controls) != [132, 198]:
        raise ValueError("Expected the two stored CB-482 runs through regulation.")
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(partial(compare, diode=diode, source=source, candidate=candidate), controls))
    result = dict(checkpoint="CB-499", hardware_verified=False,
                  scope="Cold tubes, empty filter bank, undelayed references. Only the nominal healthy divider changes. No wiring or tube capacitances added to HREF. Simulated comparison of supply loading.",
                  nominal_arm_ohm=candidate["nominal_arm_ohm"], sources_sha256={
                      p.name: sha256(p.read_bytes()).hexdigest() for p in (CONTROL, DIVIDER, diode, Path(__file__))},
                  runs=rows)
    OUTPUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    for row in rows:
        print(row["mains_V"], row["CB499"], flush=True)


if __name__ == "__main__":
    main()
