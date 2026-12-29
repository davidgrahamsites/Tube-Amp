"""Select finite loads for a low-voltage 1608A transfer measurement at its winding terminals."""
from argparse import ArgumentParser
from cmath import exp, phase
from hashlib import sha256
import json
from math import degrees, pi, radians
from pathlib import Path
import re

from check_1608a_return_drive import hammond_bridge
from check_return_bridge_waveform import SIM, measure, port_circuit
from check_return_output_feedback import injected_bridge

FREQUENCIES = (20, 82.4, 440, 1000, 5000, 10000, 20000)
# At 20 kHz the receiver is predominantly capacitive. Withhold an RC load
# from both fitted points so the check also tests the measured phase.
LOADS = {"light": (200_000, 0), "heavy": (2_740, 0), "check": (49_900, 2.7e-9)}
PROBE_R, PROBE_C = 10e6, 12e-12
R_ERROR, PROBE_R_ERROR, PROBE_C_ERROR = .001, .01, 2e-12
MAG_ERROR, PHASE_ERROR = .005, radians(.2)
TRANSFER_INVERSE_ERROR = max(abs(exp(1j * PHASE_ERROR) / (1 + e) - 1) for e in (-MAG_ERROR, MAG_ERROR))


def pair(value):
    return [value.real, value.imag]


def admittance(load, frequency):
    resistance, capacitance = load
    return 1 / resistance + 2j * pi * frequency * capacitance


def winding_fixture(deck, resistance, capacitance):
    winding = re.search(r"^Rlowcopper .*?^Rhighcopper [^\n]+", deck, re.M | re.S)
    if not winding:
        raise ValueError("Missing winding or winding copper in the existing 1608A deck")
    return "\n".join([
        "Small-signal test of an isolated winding with both terminal voltages available",
        "Vlow fp fn DC 0 AC 1", "Vreturn fn 0 0", winding[0],
        f"Rload port 0 {resistance}", f"Rprobe port 0 {PROBE_R}",
        f"Ctotal port 0 {capacitance + PROBE_C:.15g}", ".end", "",
    ])


def inverse_fit(f1, f2, y1, y2, target):
    if y1 == y2:
        raise ValueError("Identical calibration admittances")
    weight = (target - y1) / (y2 - y1)
    inverse = (1 - weight) * f1 + weight * f2
    return inverse, weight


def error_budget(frequency, f1, f2, y1, y2, target):
    """Triangle-inequality upper bound on complex H error for one stated fixture budget."""
    inverse, weight = inverse_fit(f1, f2, y1, y2, target)
    slope = abs((f2 - f1) / (y2 - y1))
    probe_uncertainty = 1 / PROBE_R * PROBE_R_ERROR / (1 - PROBE_R_ERROR) + 2 * pi * frequency * PROBE_C_ERROR
    conductance_errors = [R_ERROR / ((1 - R_ERROR) * LOADS[key][0]) for key in ("light", "heavy")]
    # The same probe remains connected for both measurements, so its error has
    # unit weight. Its tolerance affects the unprobed receiver prediction.
    transfer_errors = [
        TRANSFER_INVERSE_ERROR * (abs(f) + slope * (e + probe_uncertainty))
        for f, e in zip((f1, f2), conductance_errors)
    ]
    radius = (abs(1 - weight) * (transfer_errors[0] + slope * conductance_errors[0])
              + abs(weight) * (transfer_errors[1] + slope * conductance_errors[1])
              + slope * probe_uncertainty)
    if radius >= abs(inverse):
        return None
    return radius / (abs(inverse) - radius)


def main(sic, diode):
    original = SIM / "transformer-return-window.json"
    winding_file = SIM / "1608a-return-drive.json"
    window = json.loads(original.read_bytes())
    winding = json.loads(winding_file.read_bytes())
    for path, key in ((sic, "renegade-sic.cb296"), (diode, "renegade-us1g.cb296")):
        anchors = json.loads((SIM / "return-equalizer-trim.json").read_bytes())["source_sha256"]
        assert sha256(path.read_bytes()).hexdigest() == anchors[key]
    low_l = winding["specified_OC_H_at_1kHz_1V"]["16_ohm_winding"]
    nominal = {s: hammond_bridge(str(sic), str(diode), s, 10e-6, 1, low_l) for s in ("active", "muted")}
    stands, hashes = {}, {}
    for key, load in LOADS.items():
        deck = winding_fixture(nominal["active"], *load)
        hashes[key] = sha256(deck.encode()).hexdigest()
        stands[key] = measure(deck, ["v(port)", "v(fp)", "v(fn)"])
    rows, probe_hashes = [], {}
    for state, deck in nominal.items():
        p = port_circuit(str(sic), str(diode), state)
        probe_hashes[state] = sha256(p.encode()).hexdigest()
        assert probe_hashes[state] == window["probe_deck_sha256"][state][0] == winding["probe_deck_sha256"][state]
        port = measure(p, ["v(port)", "v(fx_return)", "i(vprobe)"])
        combined = measure(injected_bridge(deck), ["v(fp)", "v(fn)", "v(port)", "v(fx_return)"])
        for hz in FREQUENCIES:
            v = port[hz]
            y = -v["i(vprobe)"] / v["v(port)"]
            receiver = v["v(fx_return)"] / v["v(port)"]
            stored = next(r for r in window["loads"] if r["state"] == state and r["Hz"] == hz)
            assert abs(y / complex(*stored["admittance_S"]) - 1) < 1e-8
            assert abs(receiver / complex(*stored["transfer"]) - 1) < 1e-8
            probe = admittance((PROBE_R, PROBE_C), hz)
            total = {key: probe + admittance(load, hz) for key, load in LOADS.items()}
            measured = {}
            for key, readings in stands.items():
                point = readings[hz]
                measured[key] = point["v(port)"] / (point["v(fp)"] - point["v(fn)"])
            f1, f2 = 1 / measured["light"], 1 / measured["heavy"]
            y1, y2 = total["light"], total["heavy"]
            through = combined[hz]
            low = through["v(fp)"] - through["v(fn)"]
            actual = through["v(fx_return)"] / low
            third = 1 / inverse_fit(f1, f2, y1, y2, total["check"])[0]
            calculated = receiver / inverse_fit(f1, f2, y1, y2, y)[0]
            comparison = abs(calculated / actual - 1)
            held_out = abs(third / measured["check"] - 1)
            assert held_out < 1e-9 and comparison < .001, (state, hz, held_out, comparison)
            near = 1 / 200_200 + probe
            near_f, _ = inverse_fit(f1, f2, y1, y2, near)
            rows.append(dict(state=state, Hz=hz, port_Z_ohm=pair(1/y), port_Z_magnitude_ohm=abs(1/y),
                            port_Z_phase_deg=degrees(phase(1/y)), port_Y_S=pair(y), JR1_per_port=pair(receiver),
                            dummy_H_by_load={k: pair(gain) for k, gain in measured.items()},
                            independent_RC_predicted_H=pair(third), independent_RC_relative_error=held_out,
                            fitted_JR1_per_low=pair(calculated), integrated_JR1_per_low=pair(actual),
                            JR1_relative_error=comparison,
                            inverse_separation_fraction=abs(f1-f2)/(abs(f1)+abs(f2)),
                            near_pair_separation_fraction=abs(f1-near_f)/(abs(f1)+abs(near_f)),
                            complex_gain_uncertainty_bound=error_budget(hz, f1, f2, y1, y2, y)))
    record = dict(
        hardware_verified=False,
        scope="Unpowered isolated transformer test fixture. Complex H is high-winding volts divided by volts measured across the 16 ohm winding at the same frequency. A linear fixed two-port gives 1/H=A+B·Y; solve with two measured complex loads. The model uses nominal copper, 10 uH leakage, 210.4 mH excitation and no core-loss branch. This circuit check excludes large-signal saturation, thermal changes, driver losses, real parasitics and mains. Receiver transfer includes the installed receiver between the high-side port and JR1.",
        load_R_ohm_C_F=LOADS, probe_R_ohm_C_F=[PROBE_R, PROBE_C],
        uncertainty=dict(load_R_fraction=R_ERROR, probe_R_fraction=PROBE_R_ERROR, common_probe_C_error_F=PROBE_C_ERROR,
                         terminal_gain_magnitude_fraction=MAG_ERROR, terminal_gain_phase_deg=degrees(PHASE_ERROR),
                         inverse_gain_relative_error=TRANSFER_INVERSE_ERROR,
                         scope="Illustrative bounded error on each complex terminal ratio. Set the two resistor and probe values from the actual fixture. Uncertainty on the modeled receiver load and transfer is excluded. The near-pair diagnostic replaces the 2.74 kohm heavy load with 200.2 kohm."),
        probe_deck_sha256=probe_hashes, test_deck_sha256=hashes,
        source_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in (
            Path(__file__), original, winding_file, SIM / "return-equalizer-trim.json",
            Path(__file__).with_name("check_1608a_return_drive.py"), Path(__file__).with_name("check_return_bridge_waveform.py"),
            Path(__file__).with_name("check_return_output_feedback.py"))}, rows=rows)
    out = SIM / "return-winding-test-loads.json"
    temporary = out.with_suffix(".tmp")
    temporary.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    temporary.replace(out)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("sic", type=Path)
    parser.add_argument("diode", type=Path)
    args = parser.parse_args()
    main(args.sic, args.diode)
