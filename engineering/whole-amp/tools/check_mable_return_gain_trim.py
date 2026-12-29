"""Check the Mable half-winding return trim at 1 kHz using saved upstream measurements."""
from hashlib import sha256
import json
from math import isclose, pi, sqrt
from pathlib import Path

from check_return_output_feedback import loaded_winding_drive

SIM = Path(__file__).resolve().parents[1] / "simulation"
TONE = 1000
BENCH_FIXED_OHM = 4990.0


def adjustment_at_limits(trim, filters, jr1_per_bridge, rail):
    geometry = trim["geometry"]
    feedback = geometry["R910_plus_R911_ohm"]
    tol = geometry["fixed_fraction"]
    pot = geometry["series_trimmer_ohm"]
    end = geometry["end_reserve_ohm"]
    available = [BENCH_FIXED_OHM*(1+tol) + end,
                 BENCH_FIXED_OHM*(1-tol) + pot*(1-geometry["pot_fraction"]) - end]
    low_target = trim["calibration_target_JR1_Vpk"]
    full_lower, full_upper = trim["full_JR1_limits_Vpk"]
    fitted, = (r for r in filters["rows"] if r["cap_pF"] == [91, 2.2] and r["grade"] == "measured")
    i = filters["frequencies_Hz"].index(TONE)
    rows = []
    for pattern, name in ((fitted["low_indices"][i], "low"), (fitted["high_indices"][i], "high")):
        for db in (19., 21.):
            upstream, = (r for r in trim["runs"] if r["component_pattern"] == pattern
                         and r["bridge_db"] == db and r["reverb"] == "active")
            bridge_gain = 10**(db/20)
            low = upstream["low_level"]
            full = upstream["strong_level"]
            assert low["source_Vpk"] == trim["low_level_source_Vpk"]
            assert full["source_Vpk"] == trim["full_level_source_Vpk"]
            # 'signal' is before the averaged bridge. Use neither archived Hammond winding voltage.
            scale = low_target / (low["fundamentals_Vpk"]["signal"] * bridge_gain * jr1_per_bridge)
            gain = upstream["buffer_gain"] * scale
            leg = feedback / (gain-1)
            needed = [leg*(1-tol), leg*(1+tol)]
            margins = [needed[0]-available[0], available[1]-needed[1]]
            full_bridge = full["fundamentals_Vpk"]["signal"] * scale * bridge_gain
            full_jr1 = full_bridge * jr1_per_bridge
            rows.append(dict(filter_at_1kHz=name, CB441_component_pattern=pattern, bridge_gain_dB=db,
                             original_U901_gain=upstream["buffer_gain"],
                             original_100mV_bridge_input_Vpk=low["fundamentals_Vpk"]["signal"],
                             original_1p35V_bridge_input_Vpk=full["fundamentals_Vpk"]["signal"],
                             required_U901_gain=gain, nominal_ground_leg_ohm=leg,
                             nominal_trimmer_setting_ohm=leg-BENCH_FIXED_OHM,
                             required_ground_leg_with_feedback_tolerance_ohm=needed,
                             adjustment_headroom_ohm=margins,
                             predicted_U901_output_fundamental_Vpk=scale*full["fundamentals_Vpk"]["low"],
                             predicted_strong_bridge_differential_Vpk=full_bridge,
                             ideal_bridge_headroom_V=rail-full_bridge,
                             predicted_strong_JR1_Vpk=full_jr1,
                             midpoint_reachable=min(margins) >= 0,
                             strong_fundamental_in_window=full_lower <= full_jr1 <= full_upper))
    return dict(fixed_fraction=tol, pot_fraction=geometry["pot_fraction"], reserve_per_end_ohm=end,
                fixed_ohm=BENCH_FIXED_OHM, pot_ohm=pot,
                guaranteed_available_ground_leg_ohm=available, calibration_JR1_Vrms=low_target/sqrt(2),
                stored_full_JR1_window_Vpk=[full_lower, full_upper], rail_V=rail, rows=rows,
                minimum_headroom_at_low_and_high_ends_ohm=[
                    min(row["adjustment_headroom_ohm"][k] for row in rows) for k in (0, 1)],
                weakest_ideal_bridge_headroom_V=min(row["ideal_bridge_headroom_V"] for row in rows),
                all_four_reachable=all(row["midpoint_reachable"] for row in rows),
                all_four_strong_fundamentals_in_window=all(row["strong_fundamental_in_window"] for row in rows),
                method="Scale each saved 100 mV bridge-input fundamental to the common low-level Mable target. "
                       "Apply the same gain change to the separately saved 1.35 V reading. "
                       "Replace the loaded Hammond output with the same nominal Mable half winding and active "
                       "JR1 receiver in every case. Fixed parts allow ±0.1% plus 25 ppm/°C over 60 °C. "
                       "The trimmer allows ±10% plus 100 ppm/°C over 60 °C and 110.6 Ω at each end. "
                       "Headroom in ohms is the distance between the required and available resistance intervals.")


def calculate():
    names = ["return-bridge-gain-trim.json", "domestic-return-samples.json",
             "transformer-return-window.json"]
    trim, domestic, window = [json.loads((SIM / name).read_bytes()) for name in names]
    reference, = (r for r in trim["runs"] if r["component_pattern"] is None
                  and r["reverb"] == "active" and r["bridge_db"] == 20)
    model, = (r for r in domestic["rows"] if r["model"] == "MATR0206_half"
              and r["wet"] == "active" and r["copper_multiplier"] == 1
              and r["leakage_low_uH"] == 10)
    load, = (r for r in window["loads"] if r["state"] == "active" and r["Hz"] == TONE)
    limits, = (r["receiver_Vpk"] for r in window["strong_sines"]
               if r["state"] == "active" and r["Hz"] == TONE)
    assert limits == trim["full_JR1_limits_Vpk"]
    lower, upper = limits
    midpoint = sqrt(lower * upper)
    assert isclose(midpoint, trim["strong_midpoint_Vpk"])

    # Reuse the source solver to distinguish the bridge output from the two low-winding terminals.
    leakage_H = model["leakage_low_uH"] * 1e-6
    bridge, power, current, emf = loaded_winding_drive(
        TONE, upper, complex(*load["transfer"]), complex(*load["admittance_S"]),
        model["ratio"], model["high_r_ohm"], model["low_r_ohm"], model["assumed_low_H"], leakage_H)
    winding = emf + (model["low_r_ohm"] + 2j*pi*TONE*leakage_H) * current
    saved = model["demand"][str(TONE)]
    assert isclose(abs(bridge), saved["drive_Vpk"]) and isclose(power, saved["real_W"])
    strong = reference["strong_level"]["fundamentals_Vpk"]
    bridge_gain = 10 ** (reference["bridge_db"] / 20)
    bridge_per_gain = strong["signal"] * bridge_gain / reference["buffer_gain"]
    jr1_per_gain = bridge_per_gain * upper / abs(bridge)
    geometry = trim["geometry"]
    feedback = geometry["R910_plus_R911_ohm"]
    fixed = geometry["replacement_fixed_ohm"]
    pot = geometry["series_trimmer_ohm"]
    rows = {}
    for label, output in (("lower", lower), ("midpoint", midpoint), ("upper", upper)):
        gain = output / jr1_per_gain
        rows[label] = dict(JR1_Vpk=output, bridge_differential_Vpk=abs(bridge)*output/upper,
                           low_winding_terminal_Vpk=abs(winding)*output/upper, buffer_gain=gain,
                           required_ground_leg_ohm=feedback/(gain-1))

    ratio = trim["low_level_source_Vpk"] / trim["full_level_source_Vpk"]
    ref_low = reference["low_level"]["fundamentals_Vpk"]["signal"]
    linearity_error = 100 * (ref_low / (ratio * strong["signal"]) - 1)
    max_output = jr1_per_gain * (1 + feedback/fixed)
    mid = rows["midpoint"]
    starting_setting = mid["required_ground_leg_ohm"] - BENCH_FIXED_OHM
    assert 0 < starting_setting < pot and max_output < lower
    rail = 15.0  # Differential peak ceiling of the ideal CB455 bridge model.
    # Compare full-scale fundamentals only. The averaged sources do not include hard rail clipping.
    assert rows["upper"]["bridge_differential_Vpk"] < rail
    filter_source = SIM / "return-filter-parts.json"
    filter_bytes = filter_source.read_bytes()
    assert sha256(filter_bytes).hexdigest() == trim["source_sha256"][filter_source.name]
    sensitivity = adjustment_at_limits(trim, json.loads(filter_bytes), upper/abs(bridge), rail)
    inputs = [SIM/name for name in names]
    inputs += [filter_source, Path(__file__), Path(__file__).with_name("check_return_output_feedback.py"),
               Path(__file__).with_name("check_return_bridge_waveform.py")]
    return {
        "scope": "One 1 kHz tone and a nominal Mable half winding with the spring active. Four upstream component/gain cases extend the original nominal calculation. No Mable sample measurement.",
        "hardware_verified": False, "frequency_Hz": TONE,
        "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in inputs},
        "model": {k: model[k] for k in ("model", "wet", "ratio", "low_r_ohm", "high_r_ohm",
                                        "copper_multiplier", "leakage_low_uH", "assumed_low_H")},
        "CB455_reference": {"source_Vpk": trim["full_level_source_Vpk"], "buffer_gain": reference["buffer_gain"],
                            "fixed_bridge_gain_dB": reference["bridge_db"], "bridge_input_Vpk": strong["signal"],
                            "bridge_differential_Vpk": bridge_gain * strong["signal"],
                            "Hammond_low_winding_terminal_Vpk": strong["low_winding"],
                            "bridge_Vpk_per_buffer_gain": bridge_per_gain,
                            "low_vs_strong_bridge_input_gain_difference_percent": linearity_error},
        "Mable_JR1_per_low_winding_terminal_V_per_V": upper/abs(winding),
        "Mable_JR1_per_bridge_differential_V_per_V": upper/abs(bridge),
        "Mable_targets": rows,
        "existing_trim": {"feedback_ohm": feedback, "fixed_ohm": fixed, "pot_ohm": pot,
                          "nominal_ground_leg_ohm": [fixed, fixed+pot],
                          "highest_JR1_Vpk_at_zero_pot_ohm": max_output, "short_of_lower_Vpk": lower-max_output},
        "midpoint_bridge": {"ideal_rail_V": rail, "differential_peak_headroom_V": rail-mid["bridge_differential_Vpk"],
                            "ideal_modulation_fraction": mid["bridge_differential_Vpk"]/rail,
                            "modeled_real_output_W": float(power)*(midpoint/upper)**2},
        "bench_start": {"fixed_ohm": BENCH_FIXED_OHM, "series_pot_ohm": pot,
                        "predicted_midpoint_pot_setting_ohm": starting_setting,
                        "reduced_level_source_Vpk": trim["low_level_source_Vpk"],
                        "predicted_reduced_level_low_winding_terminal_Vpk": mid["low_winding_terminal_Vpk"]*ratio,
                        "reduced_level_JR1_target_Vrms": trim["calibration_target_JR1_Vrms"]},
        "upstream_filter_and_gain_limits": sensitivity,
        "limits": "Assumes the upstream pedal and buffer response scales with 1 + Rfeedback/Rground. "
                  "The Mable linear model includes the nominal active receiver, winding copper, assumed inductance "
                  "and leakage, and bridge output filter. Real winding transfer, op-amp headroom, bridge clipping, "
                  "supply loss and full-band behavior require separate verification. The four upstream cases "
                  "use a linear gain change and a fixed receiver and winding. They do not test winding variation, "
                  "gain drift after calibration, additional component combinations or faults."
    }


if __name__ == "__main__":
    out = SIM / "mable-return-gain-trim.json"
    out.write_text(json.dumps(calculate(), indent=2, allow_nan=False) + "\n")
