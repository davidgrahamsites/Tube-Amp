"""Replay the tightest CB-368 slow-current case with the intact CB-498 divider."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import check_hot_rated_protection as rated
from check_protected_mains_output import assess
from check_winding_sensor_margin import capture

SIM = rated.SIM
REFERENCE = SIM.parents[1] / "component-selection/heater-divider-rating/results/resistor-only-reference.json"
LEGACY = ("R506 b_pre href 39k", "Ct_ref b_pre href 100n", "R507 href 0 39k", "C505 href 0 100n")
OUT = SIM / "heater-array-rated-output.json"


def digest(text):
    return sha256(text.encode()).hexdigest()


def with_array(deck, arm_ohm):
    lines = deck.splitlines(keepends=True)
    assert all(lines.count(line + "\n") == 1 for line in LEGACY)
    changes = {LEGACY[0]: f"R506 b_pre href {arm_ohm:.15g}\n", LEGACY[1]: "",
               LEGACY[2]: f"R507 href 0 {arm_ohm:.15g}\n", LEGACY[3]: ""}
    return "".join(changes.get(line.rstrip("\n"), line) for line in lines)


def observe(deck, end, params, calibration, arm_ohm):
    spice = rated.baseline.amp.sp
    original_command = spice.cmd
    voltages = {}

    def command(line):
        if line.startswith("save "):
            line += " v(b_pre) v(href)"
        if line == "destroy all":
            # Take the same 100 ms coherent window as the original speaker measurement.
            time = np.asarray(spice.vector("time"))
            grid = end + (np.arange(25600) / 256 - 100) * .001
            for name in ("b_pre", "href"):
                values = np.interp(grid, time, spice.vector(f"v({name})"))
                voltages[name] = dict(mean_V=float(values.mean()), min_V=float(values.min()), max_V=float(values.max()))
        return original_command(line)

    with patch.object(spice, "cmd", command):
        trace = capture(deck, end, params, speaker_check=True)
    assert voltages and trace["steady_block_checked"] and len(trace["results"]) == 6
    identity = digest(deck)
    assessed, = assess([dict(params=params, trace=trace, deck_sha256=identity)], calibration)
    return dict(assessment=assessed, calibrated_input_cases=trace["results"], rails=voltages,
                divider_mean_A=(voltages["b_pre"]["mean_V"] - voltages["href"]["mean_V"]) / arm_ohm)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("sic", "us1g", "bav", "us1m"):
        parser.add_argument(label, type=Path)
    models = tuple(vars(parser.parse_args()).values())
    files = [SIM / (name + ".json") for name in ("hot-rated-protection", "hot-rated-protection-nominal-high",
             "preamp-winding-restart", "winding-calibration")]
    low, others, inputs, calibration = [json.loads(f.read_text()) for f in files]
    candidates = low["rows"] + others["rows"]
    assert len(candidates) == 6 and all(row["matched"] for row in candidates)
    original = min(candidates, key=lambda row: row["assessment"]["slow_margin_A"])
    a = original["assessment"]
    assert a["mains_V"] == 108 and a["matched_clean_power"] and a["rated_permitted"]
    input_row, = [r for r in inputs["rows"] if r["mains_V"] == 108 and r["params"]["preload_ohm"] == a["preload_ohm"]]
    array = json.loads(REFERENCE.read_text())["candidates"]["preferred_six_string_100k"]
    arm = array["nominal_arm_ohm"]
    assert array["total_resistors"] == 24 and array["intentional_capacitors"] == 0

    def comparison(base, end, *_):
        assert end == input_row["params"]["end_s"]
        common = rated.candidate(base, low["winding"])
        reference = rated.driven_deck(common, a["input_mVpk"])
        assert digest(reference) == a["deck_sha256"]
        saved_trace = dict(hz=a["Hz"], steady_block_checked=True, results=original["calibrated_input_cases"],
                           speaker=original["attempts"][-1])
        reference_params = dict(input_row["params"], drive_mVpk=a["input_mVpk"])
        reproduced, = assess([dict(params=reference_params, trace=saved_trace, deck_sha256=digest(reference))], calibration)
        assert reproduced == a
        trial = with_array(common, arm)
        results = []
        drive = a["input_mVpk"]
        # If the same drive misses the narrow published target, allow one correction
        # using the original low-line factory slope. Keep both waveforms' assessments.
        for _ in range(2):
            print(f"Running 108 V / 8 ohms at {drive:.7f} mV peak", flush=True)
            actual = rated.driven_deck(trial, drive)
            row = observe(actual, end, dict(reference_params, drive_mVpk=drive), calibration, arm)
            results.append(row)
            power = row["assessment"]["power_W"]
            print(f"{power:.7f} W, {row['assessment']['distortion_pct']:.7f}% THD", flush=True)
            if abs(power-25) <= .025:
                break
            drive += (25.0-power)/2.35
        return dict(duration_s=end, source_reference=a, array_runs=results)

    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp) / "main.xml")
        subprocess.run([rated.baseline.amp.loop.CLI, "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", xml, str(rated.baseline.amp.BOARD)], check=True)
        result = rated.replay_winding(input_row, "hot_copper", tuple(map(str, models)), xml, comparison)["trace"]
    outcome = dict(checkpoint="CB-499", hardware_verified=False,
                   scope="One 8-ohm, 1 kHz, 108 V/60 Hz trial, 21 kohm bias trim, hot copper at drawing resistance times 1.2358. The two 33.333 kohm equivalent arms represent 24 ideal, intact 100 kohm resistors with no intentional capacitors. Existing warm amplifier and supply models retained. The signed baseline is reproduced by deck identity and re-evaluation of its saved waveform metrics. Heater insulation transients, other mains conditions, physical temperatures and operation remain unverified for the replacement.",
                   selection="Smallest original slow-winding margin across the six matched mains cases. 198 V has the smallest original THD margin.",
                   original_divider=LEGACY, new_arm_ohm=arm, load_ohm=8, drive_source="Bsource PICKUP, peak millivolts",
                   source_sha256={str(f.relative_to(SIM.parents[2])): sha256(f.read_bytes()).hexdigest()
                                  for f in [*files, REFERENCE, Path(__file__), Path(rated.__file__)]},
                   vendor_file_sha256={name: sha256(p.read_bytes()).hexdigest() for name,p in zip(("sic", "us1g", "bav", "us1m"),models)},
                   **result)
    OUT.write_text(json.dumps(outcome, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
