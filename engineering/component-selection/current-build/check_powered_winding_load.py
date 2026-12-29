"""Check the reusable loose-winding sine load against the saved parts and return data."""
from hashlib import sha256
import json
from math import atan2, degrees, hypot, log10, pi, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIM = HERE.parents[1] / "whole-amp/simulation"


def read(path):
    return json.loads(path.read_text())


def terminal_gain_change(hz, load, winding, capacitance):
    # Hold the low winding terminal voltage fixed. Refer its source impedance
    # to the high side. Both fixtures use the same illustrative 10 MΩ, 12 pF probe.
    jw = 2j * pi * hz
    low = winding["low_r_ohm"] + jw * winding["leakage_low_uH"] * 1e-6
    mag = jw * winding["assumed_low_H"]
    z = winding["high_r_ohm"] + winding["ratio"] ** 2 * low * mag / (low + mag)
    probe_and_cap = 1 / 10e6 + jw * (12e-12 + capacitance)
    ratio = (1 + z * (1 / 49900 + probe_and_cap)) / (1 + z * (1 / load + probe_and_cap))
    return dict(Hz=hz, difference_dB=20 * log10(abs(ratio)), difference_deg=degrees(atan2(ratio.imag, ratio.real)))


def main():
    resistors = HERE / "heater-divider-array-parts.json"
    capacitors = HERE / "powered-load-capacitor.json"
    window = SIM / "transformer-return-window.json"
    model = SIM / "mable-filter-trial.json"
    r = read(resistors)["selected_trial"]
    caps = read(capacitors)["limits"]
    w = read(model)["winding"]
    assert r["part"] == "MFR50SFTE52-100K" and w["model"] == "MATR0206_half"
    resistance = 100000
    cap_F = caps["C_nominal_nF"] * 1e-9
    rms = caps["maximum_planned_sine_Vrms"]
    frequency = 20000
    # Include the fitted tolerance and the full 25-to-70 °C coefficient allowance.
    ratings = r["ratings"]
    r_min = resistance * (1 - ratings["tolerance_percent"]/100 - ratings["TCR_ppm_per_C"] * 1e-6 * 45)
    cap_max = cap_F * (1 + caps["C_tolerance_percent"]/100)
    current_c = 2 * pi * frequency * cap_max * rms
    p_each = rms**2 / r_min
    active = [s for s in read(window)["strong_sines"] if s["state"] == "active"]
    peak = max(active, key=lambda row: max(row["high_winding_range_Vpk"]))
    limit = sqrt(2) * rms
    assert p_each < ratings["P70_W"] and limit < ratings["max_working_V"]
    assert caps["comparison_bound_Vrms"] > rms and limit > max(peak["high_winding_range_Vpk"])
    qty_used = r["original_board_pcs"] + r["array_use_pcs"] + 2
    assert qty_used <= r["combined_order_pcs"]
    inputs = [resistors, capacitors, window, model]
    receipt = dict(checkpoint="CB-500", hardware_verified=False,
        scope="Loose transformer load on the selected P–B winding. Sine stress up to the fixture ceiling; winding excitation, PWM ripple and clipped transients require separate evidence.",
        fitted_resistors=2, individual_ohm=resistance, nominal_parallel_ohm=resistance / 2,
        reference_ohm=49900, nominal_resistance_difference_pct=100*(resistance/2/49900-1),
        maximum_sine_Vrms=rms, corresponding_peak_V=limit, maximum_frequency_Hz=frequency,
        cap_max_F=cap_max, cap_max_sine_Arms=current_c, resistor_min_ohm_in_screen=r_min,
        each_resistor_max_W=p_each, resistor_rated_W_through_70C=ratings["P70_W"],
        maximum_ideal_load_VA=rms*hypot(2*rms/r_min,current_c),
        strong_receiver_case_max_high_winding_Vpk=max(peak["high_winding_range_Vpk"]),
        strong_receiver_case_Hz=peak["Hz"],
        comparisons_at_fixed_low_terminal_voltage=[terminal_gain_change(f, resistance/2, w, cap_F) for f in (1000,20000)],
        actual_cap_and_probe="The two comparisons hold capacitance fixed. Measure the actual load, probe and leads.",
        resistor_purchase=dict(board_use=r["original_board_pcs"], heater_trial_use=r["array_use_pcs"],
            load_use=2, combined_pack_pieces=r["combined_order_pcs"], left=r["combined_order_pcs"]-qty_used,
            standalone_pack=r["minimum_pcs"]),
        source_sha256={str(p.relative_to(HERE.parents[2])):sha256(p.read_bytes()).hexdigest() for p in inputs})
    (HERE / "powered-winding-load-check.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(f"{p_each:.4f} W per resistor; {1000*current_c:.2f} mA capacitor; {qty_used} resistors used of {r['combined_order_pcs']}")


if __name__ == "__main__":
    main()
