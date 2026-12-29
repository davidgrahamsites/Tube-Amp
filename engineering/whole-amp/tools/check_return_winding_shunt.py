"""Check the loose 1608A return-shunt calculation and compare the three output loads."""
import cmath
import csv
import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from reduce_return_winding_shunt import HEADER, run


SIM = Path(__file__).resolve().parents[1] / "simulation"
SWITCHED_PROBES = {"no_high_probe": (0, 0), "worksheet": (1 / 10e6, 12e-12),
                   "equivalent_10x": (1 / 10e6, 17e-12), "equivalent_1x": (1 / 1e6, 110e-12)}
SHUNT = 1.0
SOURCE = 50.0
LOW_VOLTS = 0.100


def capture(path, frequency, white_rms, black_rms):
    # Deliberately give the two indicated channels different gain and delay.
    white_response = 0.97 * cmath.exp(0.04j)
    black_response = 1.06 * cmath.exp(-0.06j)
    t = np.arange(0, 801) / (100 * frequency)
    wave = math.sqrt(2) * np.exp(2j * math.pi * frequency * t)
    with path.open("w", newline="") as file:
        out = csv.writer(file)
        out.writerow(HEADER)
        out.writerows(zip(t, 0.0003 + (white_rms * white_response * wave).real,
                          -0.0001 + (black_rms * black_response * wave).real))


def winding(frequency, high_y, data, leakage):
    # Drive the independent circuit backwards from one RMS volt at the high port.
    jw = 2j * math.pi * frequency
    n = data["turns_ratio"]
    high_r = data["high_winding_DCR_ohm"]
    low_r = data["driven_winding_DCR_ohm"]
    emf = (1 + high_y * high_r) / n
    amps = n * high_y + emf / (jw * data["specified_OC_H_at_1kHz_1V"]["16_ohm_winding"])
    low = emf + (low_r + jw * leakage) * amps
    return 1 / low, amps / low


def verify():
    files = [SIM / name for name in ("return-winding-test-loads.json", "1608a-return-drive.json",
                                      "return-winding-loss.json")]
    three_loads, data, loss = [json.loads(path.read_bytes()) for path in files]
    leakage = loss["assumed_leakage_H"]
    low_r = data["driven_winding_DCR_ohm"]
    rows = []
    with TemporaryDirectory() as folder:
        test, reference = [Path(folder) / name for name in ("test.csv", "reference.csv")]
        for anchor in three_loads["rows"]:
            if anchor["state"] != "active":
                continue
            hz = anchor["Hz"]
            jw = 2j * math.pi * hz
            for load_name, (load_r, load_c) in three_loads["load_R_ohm_C_F"].items():
                external = 1 / load_r + jw * load_c
                gains = {}
                for label, (g, c) in SWITCHED_PROBES.items():
                    gain, _ = winding(hz, external + g + jw * c, data, leakage)
                    gains[label] = gain
                original = complex(*anchor["dummy_H_by_load"][load_name])
                anchor_error = abs(gains["worksheet"] / original - 1)
                assert anchor_error < 1e-7, (load_name, hz, anchor_error)
                gain, input_y = winding(hz, external, data, leakage)
                amps = LOW_VOLTS * input_y
                # Build white and black scope readings from a grounded return branch.
                black_probe = 1 / 1e6 + jw * 110e-12
                black = amps / (1 / SHUNT + black_probe)
                white = LOW_VOLTS + black
                white_probe = 1 / 10e6 + jw * 17e-12
                source = white + SOURCE * (amps + white * white_probe)
                capture(test, hz, white, black)
                capture(reference, hz, 0.02, 0.02)
                observed = run(test, reference, hz, 4, SHUNT, 1e6, 110, 1 / 0.97, low_r)["fundamental"]
                true_W = (LOW_VOLTS * amps.conjugate()).real
                errors = [abs(observed["winding_Arms"] / abs(amps) - 1),
                          abs(observed["white_to_black_Vrms"] / LOW_VOLTS - 1),
                          abs(observed["winding_input_W"] / true_W - 1),
                          abs(observed["low_winding_DCR_times_I1_squared_W"] / (low_r * abs(amps)**2) - 1)]
                assert max(errors) < 1e-10
                relative_gain = {name: 20 * math.log10(abs(value / gain)) for name, value in gains.items()}
                relative_phase = {name: math.degrees(cmath.phase(value / gain)) for name, value in gains.items()}
                high = gain * LOW_VOLTS
                rows.append(dict(load=load_name, Hz=hz, bare_load_reflected_Z_ohm=[(1 / external / data["turns_ratio"]**2).real,
                                                                                   (1 / external / data["turns_ratio"]**2).imag],
                                 actual_low_terminal_Vrms=LOW_VOLTS, required_50_ohm_source_open_circuit_Vrms=abs(source),
                                 if_source_set_to_0p1_V_open_circuit_low_terminal_Vrms=LOW_VOLTS**2 / abs(source),
                                 high_voltage_Vrms=abs(high), winding_current_mArms=1e3 * abs(amps),
                                 input_W=true_W, copper_low_DCR_estimate_W=low_r * abs(amps)**2,
                                 copper_high_DCR_estimate_W=data["high_winding_DCR_ohm"] * abs(high * external)**2,
                                 high_copper_factor_vs_resistor_current_alone=abs(external * load_r)**2,
                                 probe_gain_change_dB=relative_gain, probe_phase_change_deg=relative_phase,
                                 saved_three_load_model_relative_error=anchor_error,
                                 synthetic_capture_max_relative_error=max(errors)))
    paths = [*files, Path(__file__), Path(__file__).with_name("reduce_return_winding_shunt.py"),
             Path(__file__).with_name("reduce_return_winding_ratio.py"),
             Path(__file__).with_name("reduce_return_winding_capture.py")]
    return dict(checkpoint="CB-462", hardware_verified=False, rows=rows, frequency_points=7, loads=3,
                equipment_assumed_for_source_example="50 ohm Thevenin source and 1 ohm noninductive return shunt; scope white 10 Mohm and 17 pF, black 1 Mohm and 110 pF. High side has only the named dummy load unless comparing added probe burdens.",
                probe_comparison="Parallel tip impedance examples with upper specified C and nominal R from the P2220 manual. They represent effective differential loads, with no common-mode capacitance model. No probe ownership, lead values or DUT parasitics inferred.",
                scope="Linear RMS sine calculation at 0.100 V actual low-terminal voltage. Conditional winding model only. Small-signal and source setting examples apply only with the stated parts; the calculation makes no large-level or core-loss claim.",
                sources={"Hammond drawing": "https://www.hammfg.com/files/parts/pdf/1608A.pdf",
                         "Tektronix P2220 manual, table 2": "https://download.tek.com/manual/071146400.pdf",
                         "Tektronix common grounds": "https://www.tek.com/en/documents/whitepaper/abcs-of-probes-primer"},
                source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})


if __name__ == "__main__":
    receipt = verify()
    destination = SIM / "return-winding-shunt-checks.json"
    destination.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(f"{len(receipt['rows'])} synthetic load/frequency checks. Output: {destination.name}")
