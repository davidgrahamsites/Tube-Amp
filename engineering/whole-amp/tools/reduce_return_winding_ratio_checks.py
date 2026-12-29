"""Verify two-channel reduction against an analytic source and three known loads."""
import cmath
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

import reduce_return_winding_capture as current
import reduce_return_winding_measurements as sheet
import reduce_return_winding_ratio as ratio


PARTS = {"light_R_ohm": 200000, "heavy_R_ohm": 2740, "check_R_ohm": 49900,
         "check_C_pF": 2700, "probe_R_ohm": 10e6, "probe_C_pF": 12, "common_lead_C_pF": 8}
SIM = sheet.SIM


def csv_signal(path, hz, transfer, phase, level):
    # Instrument A reads 1.03× with 50 ns delay; B reads 0.94× with 350 ns delay.
    samples = np.arange(385.)
    t = (samples + 0.06 * np.sin(samples)) / (64 * hz)
    w = math.tau * hz
    low = 0.02 + 1.03 * level * np.cos(w * (t - 50e-9) + phase)
    high = -0.011 + 0.94 * level * abs(transfer) * np.cos(w * (t - 350e-9) + phase + cmath.phase(transfer))
    np.savetxt(path, np.column_stack([t, low, high]), delimiter=",", header=",".join(ratio.HEADER), comments="")


def check_winding_setup(folder):
    calibration = folder / "sample-calibration.csv"
    capture = folder / "sample-check.csv"
    csv_signal(calibration, 1000, 1, .4, .1)
    transfer = cmath.rect(15.81, math.radians(-12.5))
    csv_signal(capture, 1000, transfer, -.2, .1)
    command = [sys.executable, ratio.__file__, str(capture), "--calibration", str(calibration),
               "--frequency-hz", "1000", "--load", "check"]
    flags = ["--unit", "Synthetic Mable MATR0206", "--low-terminals", "8", "0",
             "--high-terminals", "P1", "B"]
    completed = subprocess.run(command + flags, check=True, capture_output=True, text=True)
    result = json.loads(completed.stdout)
    assert result["winding_setup"] == {"unit": "Synthetic Mable MATR0206",
                                      "low": {"positive": "8", "reference": "0"},
                                      "high": {"positive": "P1", "reference": "B"}}
    assert set(result["worksheet_fields"]) == {"check_gain_V_per_V", "check_phase_deg"}
    assert abs(result["corrected_ratio"]["gain_V_per_V"] - 15.81) < 1e-10
    assert abs(result["corrected_ratio"]["phase_deg"] + 12.5) < 1e-10
    legacy = ratio.run(capture, calibration, 1000, 4, "check")
    assert "winding_setup" not in legacy and "blue" not in legacy["scope"]
    assert legacy["corrected_ratio"] == result["corrected_ratio"]
    for invalid in (flags[:-3], flags[:-1] + ["P1"]):
        rejected = subprocess.run(command + invalid, capture_output=True, text=True)
        assert rejected.returncode == 2 and "Ratio capture error" in rejected.stderr

    # Physically reversing the indicated high channel changes the phase.
    # Changing terminal labels alone must never change the fitted phasor.
    csv_signal(capture, 1000, -transfer, -.2, .1)
    reversed_sample = ratio.run(capture, calibration, 1000, 4, "check", unit="Synthetic Mable MATR0206",
                                low_terminals=("8", "0"), high_terminals=("B", "P1"))
    assert abs(reversed_sample["corrected_ratio"]["phase_deg"] - 167.5) < 1e-10
    return result["winding_setup"]


def test(folder):
    fixture = list(csv.reader((SIM / "return-winding-measurement-template.csv").read_text().splitlines()))
    fields = {row[0]: row for row in fixture[1:]}
    for key in sheet.TEXT:
        fields[key][1] = "Analytic CB-454 regression fixture only"
    for key, value in PARTS.items():
        fields[key][1:3] = [str(value), str(value * 1e-6)]
    for key in sheet.LIMITS:
        fields[key][1] = "0.001"
    comparisons = []
    calibration = folder / "reference.csv"
    capture = folder / "winding.csv"
    # Represent a complex source voltage and its series impedance, independently
    # of both the voltage-fit implementation and the two-load worksheet solver.
    for column, frequency in enumerate(sheet.FREQUENCIES, 3):
        hz = float(frequency)
        w = math.tau * hz
        gain = cmath.rect(16, math.radians(179.7)) / (1 + 1j * hz / 15000)
        source_impedance = 1800 + 1j * w * 0.015
        common = 1 / PARTS["probe_R_ohm"] + 1j * w * 1e-12 * (PARTS["probe_C_pF"] + PARTS["common_lead_C_pF"])
        csv_signal(calibration, hz, 1, 0.489, .21)
        for name in sheet.LOADS:
            y = common + 1 / PARTS[name + "_R_ohm"]
            if name == "check":
                y += 1j * w * PARTS["check_C_pF"] * 1e-12
            expected = gain / (1 + source_impedance * y)
            csv_signal(capture, hz, expected, -1.482, .13)
            result = ratio.run(capture, calibration, hz, 4, name)
            for key, value in result["worksheet_fields"].items():
                fields[key][column] = str(value)
            corrected = result["corrected_ratio"]
            estimated = cmath.rect(corrected["gain_V_per_V"], math.radians(corrected["phase_deg"]))
            error = estimated / expected
            assert abs(error - 1) < 1e-11, (frequency, name, error)
            comparisons.append({"Hz": hz, "load": name, "expected_gain_V_per_V": abs(expected),
                                "corrected_gain_V_per_V": corrected["gain_V_per_V"],
                                "expected_phase_deg": math.degrees(cmath.phase(expected)),
                                "corrected_phase_deg": corrected["phase_deg"],
                                "relative_error": abs(error - 1)})

    rows = folder / "synthetic-worksheet.csv"
    with rows.open("w", newline="") as stream:
        csv.writer(stream).writerows(fixture)
    solved = sheet.run(rows, None)
    assert len(solved["rows"]) == 7 and all(not r["issues"] for r in solved["rows"])
    # Check a high winding lag close to −180° on the principal phase interval.
    expected = cmath.rect(10., math.radians(-179.75))
    csv_signal(capture, 20000., expected, .22, .12)
    wrap = ratio.run(capture, calibration, 20000., 4, "heavy")["corrected_ratio"]
    assert abs(wrap["gain_V_per_V"] - 10) < 1e-10 and abs(wrap["phase_deg"] + 179.75) < 1e-10

    # Retain the original current and load-power CSV behavior for both header formats.
    t = np.linspace(0., .004, 401)
    low = np.cos(math.tau * 1000 * t)
    results = []
    for include_high in (False, True):
        voltages = [t, low, .2 * low]
        labels = list(current.INPUT_COLUMNS)
        if include_high:
            voltages.append(2 * low)
            labels.append(current.OUTPUT_COLUMN)
        row = folder / "power.csv"
        np.savetxt(row, np.column_stack(voltages), delimiter=",", header=",".join(labels), comments="")
        trace = current.read_capture(row.read_bytes())
        result = current.reduce_window(trace, 1, 40 if include_high else None, 0)
        assert abs(result["input_real_W"] - .1) < 1e-13
        if include_high:
            assert abs(result["input_less_external_load_W"] - .05) < 1e-13
        results.append(result["input_real_W"])

    csv_signal(calibration, 20000., 0., .7, .12)
    try:
        ratio.run(capture, calibration, 20000., 4, "heavy")
    except ValueError as exc:
        assert "no resolvable fundamental" in str(exc)
    else:
        raise AssertionError("A calibration with one flat channel was accepted")
    sample_setup = check_winding_setup(folder)
    return {"checkpoint": "CB-454", "hardware_measured": False, "single_load_synthetic_setup": sample_setup,
            "fixture": "Analytic voltage source and series impedance. Gains 1.03/0.94, delays 50/350 ns, DC offsets 20/-11 mV. Positive transfer angle means high leads low. Independent time origins and nonuniform sample spacing.",
            "channel_only_indicated_gain_error_percent": (0.94 / 1.03 - 1) * 100,
            "channel_only_phase_error_at_20k_deg": -360 * 20000 * 300e-9,
            "transfer_checks": comparisons, "worksheet_frequencies_consistent": len(solved["rows"]),
            "negative_phase_check_deg": wrap["phase_deg"], "flat_calibration_rejected": True,
            "original_current_inputs_W": results,
            "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in
                              [Path(__file__), Path(ratio.__file__), Path(sheet.__file__),
                               Path(current.__file__), SIM / "return-winding-measurement-template.csv", sheet.MODEL]}}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        receipt = test(Path(directory))
    path = SIM / "return-winding-ratio-checks.json"
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    pending.replace(path)
    print(len(receipt["transfer_checks"]), "synthetic transfer pairs checked across",
          receipt["worksheet_frequencies_consistent"], "worksheet frequencies")
