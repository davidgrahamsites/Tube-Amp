"""Find the clean guitar input for a 25 W fundamental at 198 V with the CB-495 return trim fixed."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import check_mable_rated_speaker as matched
import check_output_copper_drive
import check_winding_sensor_margin as sensor
from check_output_copper_drive import audio, phasor


PROBES = ("htct", "s_t", "bias_tap", "s_a", "hv_a", "s_b", "hv_b", "bias_grid", "ot_4", "heater")
OUTPUT = matched.SIM / "mable-playing-rating.json"


def rms(values):
    return float(np.sqrt(np.mean(values**2)))


def driven(deck, mV):
    old = matched.one_line(deck, "Bsource PICKUP 0 V=")
    _, sine = old.split("*V(envelope)", 1)
    return matched.change(deck, old, f"Bsource PICKUP 0 V={mV/1000:.17g}*V(envelope)" + sine)


def steady_winding_sensor(t, waves, end):
    """Use the original CB-349 ADC, calibration, phase bounds and filter on the last playing block."""
    calibration = matched.read(matched.SIM / "winding-calibration.json")
    grid = np.arange(round(.4/sensor.STEP)+1)*sensor.STEP
    ct, heater = (np.interp(grid+end-.4, t, waves[n]) for n in ("htct", "heater"))
    readings = []
    offset = (sensor.OFFSET_V+sensor.ADC_FS/(2*(2**23-1)))/sensor.SHUNT
    for phase, (times, volts, reference) in enumerate(sensor.adc_samples(grid, ct, heater/12)):
        high = abs(volts)/sensor.SHUNT*(1+sensor.GAIN_ERROR)+offset
        for skew in (-sensor.PHASE_SKEW, 0., sensor.PHASE_SKEW):
            positive = np.interp(times-skew,times,reference) >= 0
            _, fast, _, slow = sensor.detectors((high*positive, high*~positive),times,50,True)
            last = round(.100*sensor.RATE)
            readings.append({"clock_phase": phase, "heater_skew_us": round(skew*1e6),
                             "slow_calibrated_high_A": calibration["high_scale"]*float(slow[-last:].max()),
                             "fast_calibrated_high_A": calibration["high_scale"]*float(fast[-last:].max())})
    slow_max = max(r["slow_calibrated_high_A"] for r in readings)
    fast_max = max(r["fast_calibrated_high_A"] for r in readings)
    return {"method": "Apply the original two ADC phases and three heater phase offsets. The slow reading assumes the final 100 ms of playing repeats. The fast reading uses the same final 100 ms. This covers steady playing after the pickup level is set.",
            "slow_limit_A": calibration["selected"]["threshold_A"], "fast_limit_A": sensor.FAST_A,
            "highest_slow_A": slow_max, "highest_fast_A": fast_max,
            "steady_slow_margin_A": calibration["selected"]["threshold_A"]-slow_max,
            "steady_fast_margin_A": sensor.FAST_A-fast_max, "phase_cases": readings}


def observe(deck, drive, end, steps, output, check_sensor):
    print(f"Starting 198 V rating check at {drive:.7f} mV peak, {end:g} s, {steps} steps per tone cycle", flush=True)
    t, waves = matched.run_transient(deck, matched.NODES + PROBES, end, steps, .405)
    windows = []
    for lag in (.3, .2, .1, 0):
        grid = end - lag + (np.arange(25600) / 256 - 100) / 1000
        w = {n: np.interp(grid, t, a) for n, a in waves.items()}
        signal = w["speaker"]
        h = 2 * np.abs(np.fft.rfft(signal)[100*np.arange(1, 11)]) / len(signal)
        ct_A = w["htct"]/.1
        windows.append({
            **audio(signal), "end_s": end-lag, "speaker_total_AC_W": float(signal.var())/8,
            "speaker_total_including_DC_W": float(np.mean(signal**2))/8, "speaker_harmonics_Vpk": h.tolist(),
            "fundamental_Vpk": {n: float(abs(phasor(w[n]))) for n in ("pickup", "jack_tip", "low", "fx_return", "mix_out", "pi_g1", "speaker")},
            "Mains_CT": {"shunt_ohm": .1, "rms_A": rms(ct_A), "peak_abs_A": float(np.max(abs(ct_A)))},
            "winding_rms_A": {"bias_tap_section": rms((w["s_t"]-w["bias_tap"])/5.096665069357915),
                              "HT_A_outer_section": rms((w["s_a"]-w["hv_a"])/25.637680930642087),
                              "HT_B": rms((w["s_b"]-w["hv_b"])/30.734346000000002)},
            "mean_V": {n: float(w[n].mean()) for n in ("b_main", "b_pre", "screen_limited", "bias_grid")},
        })
    result = {"input_mVpk": drive, "steps_per_audio_period": steps, "duration_s": end,
              "portable_deck_sha256": matched.fixture_hash(deck), "last_four_100ms": windows}
    if check_sensor:
        result["steady_winding_sensor"] = steady_winding_sensor(t, waves, end)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(f"Completed {drive:.7f} mV / {steps} steps: " + str([(w["power_W"], w["distortion_pct"]) for w in windows]), flush=True)


def summarize(case_files, paired_file, output):
    """Compare the two step sizes at the selected drive and retain the other driven case."""
    paired = matched.read(paired_file)
    rows = [matched.read(f) for f in case_files]
    if len({r["duration_s"] for r in rows}) != 1:
        raise ValueError("Use equal durations at both resolutions and at the bracketing input")
    drives = {r["input_mVpk"] for r in rows}
    candidates = sorted(
        (sorted((r for r in rows if r["input_mVpk"] == mV), key=lambda r: r["steps_per_audio_period"]) for mV in drives),
        key=lambda same: (-len(same), abs(same[-1]["last_four_100ms"][-1]["power_W"]-25)))
    selected = candidates[0]
    if len({r["steps_per_audio_period"] for r in selected}) < 2:
        raise ValueError("The selected drive needs two distinct time steps")
    coarse = selected[0]["last_four_100ms"][-1]
    prior, fine = selected[-1]["last_four_100ms"][-2:]
    power = fine["power_W"]
    residual = abs(power-25)
    step_change = power-coarse["power_W"]
    settle_change = power-prior["power_W"]
    allowance = abs(step_change) + abs(settle_change)
    original = paired["conditions"]["pickup_source_mVpk"]
    drive = selected[-1]["input_mVpk"]
    cap = matched.SIM / "winding-calibration.json"
    with_sensor = [r for r in selected if "steady_winding_sensor" in r]
    sense = max(with_sensor, key=lambda r: r["steps_per_audio_period"]) if with_sensor else None
    decision = {
        "input_mVpk": drive, "source_increase_pct": 100*(drive/original-1),
        "fundamental_W": power, "THD_pct": fine["distortion_pct"], "total_AC_W": fine["speaker_total_AC_W"],
        "absolute_distance_from_25_W": residual, "fine_minus_coarse_W": step_change,
        "last_minus_previous_100ms_W": settle_change, "sum_absolute_observed_changes_W": allowance,
        "meets_25W_window_including_observed_changes": residual+allowance < .025,
        "under_5pct_THD_at_both_steps": max(prior["distortion_pct"], fine["distortion_pct"], coarse["distortion_pct"]) < 5,
        "winding_rms_A": fine["winding_rms_A"], "Mains_CT": fine["Mains_CT"],
    }
    if sense:
        decision["steady_winding_sensor"] = {"steps_per_audio_period": sense["steps_per_audio_period"],
            **{k: v for k, v in sense["steady_winding_sensor"].items() if k != "phase_cases"}}
    upper = [r for r in rows if r["input_mVpk"] > drive and r["steps_per_audio_period"] == selected[-1]["steps_per_audio_period"]]
    if upper:
        next_run = min(upper, key=lambda r: r["input_mVpk"])
        next_power = next_run["last_four_100ms"][-1]["power_W"]
        decision["higher_drive_check"] = {
            "input_mVpk": next_run["input_mVpk"], "power_W": next_power,
            "slope_W_per_mVpk": (next_power-power)/(next_run["input_mVpk"]-drive)}
    result = {
        "checkpoint": "CB-504", "hardware_verified": False, "equal_drive_reference": paired_file.name,
        "task": "Check if the Mable circuit can deliver a 25 W fundamental into the 8 Ω resistor below 5% harmonic distortion. Keep the return trim fixed and change only guitar input amplitude.",
        "condition": "Same 198 Vrms 50 Hz, 220 V selector, original 39 kΩ heater divider, drawing-resistance transformer and spring-send load as the equal-input comparison. The test uses one 1 kHz clean tone.",
        "measurement": "Use the original 256 samples per 1 kHz cycle and coherent 100 ms power and H2–H10 distortion calculation. Each window contains five whole mains cycles. The result keeps the last four windows at each input.",
        "current_readings": "The 0.100 Ω center-tap shunt carries pulses from both HT halves on alternate mains half-cycles. Compare winding ratings with each section current. Compare protection settings with the calibrated detector readings.",
        "limits": "The archived target is |P1 − 25 W| < 0.025 W and H2–H10 distortion < 5%. For this replay the reported numerical allowance adds the last 100 ms power change to the measured step-size change. The allowance is a numerical check, not a hardware tolerance.",
        "test_input": "The equivalent fixed-drive JR1 loss and the local slope of about 3.11 W per mV in output-copper-drive.json set the first input estimate. The upper input checks the slope.",
        "equal_drive_pickup_mVpk": original, "unchanged_return_lower_leg_ohm":
            paired["calibration"]["fixed_lower_leg_ohm"]+paired["calibration"]["unadjusted_trimmer_ohm"],
        "decision": decision,
        "remaining": "Measure the return transformer sample and its calibrated gain, then check actual power, distortion, protection and heating. This model does not qualify another mains setting, a changed heater or plate supply, a speaker cabinet or wet spring audio.",
        "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in
                         (paired_file, Path(__file__), cap, Path(sensor.__file__), Path(check_output_copper_drive.__file__))},
        "runs": rows}
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return decision


def main():
    if sys.argv[1:2] == ["summarize"]:
        parser = argparse.ArgumentParser(description="Summarize matched-step 25 W tests and the bracketing input")
        parser.add_argument("cases", nargs="+", type=Path)
        parser.add_argument("--equal-drive", type=Path, default=matched.OUTPUT)
        parser.add_argument("--output", type=Path, default=OUTPUT)
        args = parser.parse_args(sys.argv[2:])
        print(json.dumps(summarize(args.cases, args.equal_drive, args.output), indent=2))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=5, metavar="FILE", help="SiC, US1G, BAV199, US1M, TLV9152")
    parser.add_argument("--warm-state", type=Path, default=matched.OUTPUT)
    parser.add_argument("--mV", type=float, required=True)
    parser.add_argument("--steps", type=int, default=256)
    parser.add_argument("--seconds", type=float, default=.9)
    parser.add_argument("--winding-sensor", action="store_true", help="Apply the CB-349 calibrated detector to the final playing block")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.seconds < .5 or abs(args.seconds*50-round(args.seconds*50)) > 1e-8:
        parser.error("Use at least half a second and a whole number of mains periods")
    volts = matched.read(args.warm_state)["warm_state_V"]
    original = matched.rated_network(args.models)
    mable = matched.networks(args.models, original)["mable"]
    deck = driven(matched.warm_source(mable, volts), args.mV)
    observe(deck, args.mV, args.seconds, args.steps, args.output, args.winding_sensor)


if __name__ == "__main__":
    main()
