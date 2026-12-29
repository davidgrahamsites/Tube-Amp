"""CB-504. Compare the clean 198 V / 50 Hz, normalled playing path at unchanged guitar level."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import itertools
import json
from math import log10, sqrt
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

import check_loaded_return_mix
import check_mable_filter_trial
import check_rated_loop_levels
from check_loaded_return_mix import change, sp
from check_mable_filter_trial import model_paths, set_gain, trial_decks
from check_rated_loop_levels import SIM, baseline, replay_winding
from return_pedal_reference import fixture_hash

TONE = 1000
LOAD = 8
NODES = ("pickup", "external_send", "jack_tip", "low", "fx_return", "mix_out",
         "pi_g1", "pi_k", "speaker", "b_main", "b_pre", "b_early", "screen_limited", "href")
SLOW_NODES = ("b_main", "mid", "b_screen", "b_pre", "b_early", "bias_raw", "bias_filter",
              "bias_out", "href", "cup", "centre", "clo")
RATED = SIM / "rated-loop-levels.json"
FILTER = SIM / "mable-filter-trial.json"
OUTPUT = SIM / "mable-rated-speaker.json"


def read(path):
    return json.loads(path.read_bytes())


def one_line(deck, prefix):
    line, = (s for s in deck.splitlines() if s.startswith(prefix))
    return line


def rated_network(files):
    """Rebuild and verify the specific archived playing-level deck before changing anything."""
    reference = read(RATED)
    copper = next(r for r in read(SIM / "output-copper-drive.json")["rows"]
                  if r["mains_V"] == 198 and r["mode"] == "drawing_copper")
    original, = (r for r in read(SIM / "preamp-winding-restart.json")["rows"]
                 if r["deck_sha256"] == copper["original_CB354_deck_sha256"])

    def get_network(deck, end, *_):
        drive = reference["input_mVpk"] / 1000
        deck, count = re.subn(r"(?m)^(Bsource PICKUP 0 V=)[^*]+",
                              lambda m: m[1] + str(drive), deck)
        assert count == 1 and sha256(deck.encode()).hexdigest() == reference["deck_sha256"]
        assert abs(end - reference["end_s"]) < 1e-8
        return deck

    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp) / "main.xml")
        subprocess.run([baseline.amp.loop.CLI, "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", xml, str(baseline.amp.BOARD)], check=True, capture_output=True)
        return replay_winding(original, copper["mode"], files[:4], xml, get_network)["trace"]


def networks(files, original):
    filter_record = read(FILTER)
    row = filter_record["rows"]["one_stage"]
    leg = 4990 + row["trimmer_ohm"]
    models = model_paths([files[0], files[1], files[4]])
    candidate = set_gain(trial_decks(models, filter_record["winding"])["one_stage"], leg, 20)
    assert fixture_hash(candidate) == row["deck_sha256"]
    vendor, = (s for s in candidate.splitlines() if s.startswith(".include") and "OPAx134" in s)
    wet = candidate[candidate.index("D601 SEND_IN"):candidate.index("\n.end\n", candidate.index("D601 SEND_IN"))]
    # These three physical conditions must be identical in the original-return and Mable circuits.
    common = change(original, "R616 OUT_BUF OUT_AC 100.0", "R616 OUT_BUF OUT_AC 560.0")
    common = change(common, "Creturn jack_tip 0 500p", "* Empty J4 has no external pedal cable")
    common = change(common, "VWET OUT_BUF 0 0", vendor + "\n" + wet)
    common = change(common, "EXloop_U901_0 low 0 loop_n88 loop_n89 100000",
                    "Xloop_U901_0 loop_n88 loop_n89 pos15 neg15 low OPAx134")
    # Reuse the calibrated filter through the winding, line harness, and open receiver shunts.
    branch = candidate[candidate.index("RBLEED port 0 680k"):candidate.index("\nD601 SEND_IN")]
    branch = change(branch, ".options method=trap maxord=2", "* Use the power circuit time integration")
    mable = change(common, one_line(common, "Epa "), branch)
    for prefix in ("Cblock_pa ", "Rout_pa ", "Rbleed_pa ", "Rextra_pa "):
        mable = change(mable, one_line(mable, prefix), "* Replaced " + prefix.strip())
    mable = change(mable, "Rloop_909 0 loop_n89 10k", f"Rloop_909 0 loop_n89 {leg:.14g}")
    return {"reference": common, "mable": mable}


def warm_source(deck, voltages):
    """Start at the archived circuit's settled 50 Hz phase. Retain the rectifier/HT dynamics."""
    ic = one_line(deck, ".ic ")
    deck = change(deck, ic, ".ic " + " ".join(f"v({n})={voltages[n]:.15g}" for n in SLOW_NODES))
    return change(deck, "Vdrive_env envelope 0 PWL(0.00000000 0 0.40000000 0 0.50000000 1)",
                  "Vdrive_env envelope 0 PWL(0 0 .004 1)")


def run_transient(deck, nodes, duration, steps, keep_seconds):
    sp.load(deck)
    try:
        sp.cmd("option itl4=300")
        sp.cmd("save " + " ".join(f"v({n})" for n in nodes))
        step = 1 / (TONE * steps)
        sp.cmd(f"tran {step:.15g} {duration:.12g} {max(0, duration-keep_seconds):.12g} {step:.15g}")
        t = np.asarray(sp.vector("time"))
        if not t.size or t[-1] < duration-1e-9:
            raise RuntimeError(("Transient did not complete", sp.logs[-12:]))
        return t, {n: np.asarray(sp.vector(f"v({n})")) for n in nodes}
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def warm_rails(original):
    _, waves = run_transient(original, SLOW_NODES, 4.6, 125, .0002)
    return {n: float(w[-1]) for n, w in waves.items()}


def analyze(t, waves, end):
    # Each 20 ms window contains one mains cycle, two rectified half-cycles and twenty audio cycles.
    phase = np.arange(20 * 256) / 256
    window = {}
    for name, samples in waves.items():
        y = np.interp(end + (phase-20)/TONE, t, samples)
        freq = 2 * np.abs(np.fft.rfft(y)[20*np.arange(1, 11)])/len(y)
        fundamental = float(freq[0])
        window[name] = {"fundamental_Vpk": fundamental, "mean_V": float(y.mean()),
                        "min_V": float(y.min()), "max_V": float(y.max())}
        if name == "speaker":
            ac_rms = float(np.std(y))
            window[name].update(fundamental_W=fundamental**2/(2*LOAD),
                                total_AC_W=ac_rms**2/LOAD, total_including_DC_W=float(np.mean(y*y))/LOAD,
                                harmonics_2_to_10_pct=float(100*np.linalg.norm(freq[1:])/freq[0]),
                                harmonics_1_to_10_Vpk=freq.tolist())
    return window


def run_case(job):
    label, deck, duration, steps = job
    print(f"Running {label}, {steps} steps per audio period, {duration:g} s", flush=True)
    t, waves = run_transient(deck, NODES, duration, steps, .082)
    windows = [analyze(t, waves, duration-offset) for offset in (.06, .04, .02, 0)]
    print(f"{label} reached {t[-1]:.6f} s, {windows[-1]['speaker']['fundamental_W']:.5f} W", flush=True)
    return {"design": label, "steps_per_audio_cycle": steps, "end_s": float(t[-1]),
            "deck_sha256": fixture_hash(deck), "last_four_mains_cycles": windows}


def report(runs, control, volts, files):
    archive = read(RATED)
    archived = archive["windows"][-1]
    trial = read(FILTER)
    stage = trial["rows"]["one_stage"]
    gain = stage["low_level_JR1_Vrms"] * sqrt(2) / .100
    paired = {(r["design"], r["steps_per_audio_cycle"]): r["last_four_mains_cycles"] for r in runs}
    steps = sorted({n for _, n in paired})
    ref, mable = [paired[name, steps[-1]][-1] for name in ("reference", "mable")]
    short = control["last_four_mains_cycles"][-1]["speaker"]

    def power_difference(step, window):
        return (paired["mable", step][window]["speaker"]["fundamental_W"]
                - paired["reference", step][window]["speaker"]["fundamental_W"])

    path = ("jack_tip", "low", "fx_return", "mix_out", "pi_g1", "speaker")
    sources = [RATED, FILTER, SIM / "output-copper-drive.json", SIM / "preamp-winding-restart.json",
               Path(__file__), Path(check_mable_filter_trial.__file__), Path(check_rated_loop_levels.__file__),
               Path(check_loaded_return_mix.__file__), *map(Path, files)]
    return {
        "checkpoint": "CB-504", "hardware_verified": False, "power_load_ohm": LOAD,
        "scope": "Compare the two return circuits at the identical guitar source setting used for the original 25 W run. Only the clean channel and one mains condition were tested.",
        "conditions": {
            "mains": "198 Vrms, 50 Hz, 220 V selector. Hammond mains copper, rectifier current and rail sag are active. The preamp regulator holds 267.11 V. Low-voltage rails use ideal ±15 V sources.",
            "pickup_source_mVpk": archive["input_mVpk"], "frequency_Hz": TONE,
            "signal": "Full clean volume, 20 kΩ pickup source resistance and 470 pF input cable. J3 SEND feeds a 10 kΩ / 2 nF recorder. J4 is empty and its normal contact carries the clean signal.",
            "output": "6.6 kΩ valve load. Equal 73.25 Ω primary halves. Secondary copper is 0.225 Ω through the fixed 4 Ω feedback tap and 0.259 Ω through the selected 8 Ω speaker tap. The load is a resistor.",
            "heater_reference": "39 kΩ and 100 nF from preamp B+ to heater reference and the same values from heater reference to ground. The later CB-498/499 33.333 kΩ arms with no intentional capacitors were not used.",
            "plate_bank": "The CB-363 series bank has two 220 µF capacitors. The later parallel 56 µF bank and revised cutoff startup circuit are outside this comparison.",
            "common_changes_from_CB363": "Remove the 500 pF external J4 cable. Use the TI OPA134 model at U901, retain ideal SEND followers, adopt R616 at 560 Ω and use the spring circuit with the send active and zero independent tank pickup signal. R601 stays at 1.37 MΩ.",
            "return_comparison": "Reference uses the CB-363 linear return stage and its original 10 kΩ U901 lower leg. Mable uses the CB-495 one-stage filter, 20 dB averaged bridge, low-pass output network, half winding and harness with the receiver shunts open. The calibrated lower leg stays fixed.",
            "winding": trial["winding"], "whole_amp_temperature_C": 27,
            "wet_signal": "The send loads the return circuit. The model includes no mechanical transfer through the spring tank.",
        },
        "calibration": {
            "source": FILTER.name, "temperature_C": 85, "pedal_source_Vpk": .100,
            "pedal_source_ohm": 100, "cable_pF": 500, "JR1_Vrms": stage["low_level_JR1_Vrms"],
            "pedal_source_to_JR1_V_per_V": gain, "fixed_lower_leg_ohm": 4990,
            "unadjusted_trimmer_ohm": stage["trimmer_ohm"],
            "JR1_expected_from_archived_J4_Vpk": gain * archived["nodes"]["jack_tip"]["fundamental_Vpk"],
            "JR1_expected_from_actual_J4_Vpk": gain * mable["jack_tip"]["fundamental_Vpk"],
            "JR1_actual_minus_expected_from_actual_J4_Vpk":
                mable["fx_return"]["fundamental_Vpk"] - gain * mable["jack_tip"]["fundamental_Vpk"],
            "basis": "The calibration is referenced to the external pedal source. Multiplying it by the internal J4 level gives an approximate prediction. The source impedance and temperature differ.",
        },
        "matched_comparison": {
            "power_difference_W": power_difference(steps[-1], -1),
            "power_change_pct": 100 * (mable["speaker"]["fundamental_W"] / ref["speaker"]["fundamental_W"] - 1),
            "distortion_change_percentage_points":
                mable["speaker"]["harmonics_2_to_10_pct"] - ref["speaker"]["harmonics_2_to_10_pct"],
            "signal_change_dB": {n: 20 * log10(mable[n]["fundamental_Vpk"] / ref[n]["fundamental_Vpk"]) for n in path},
            "interpretation": "The expected 1 kHz level reduction is visible at JR1 and passes to the mixer and phase splitter. The power stage compresses the difference. Keep the lower-leg setting until the actual return transformer has been measured.",
        },
        "numerical_checks": {
            "method": "Use complete 20 ms mains periods at the same phase, each containing twenty 1 kHz cycles. Interpolate each period to 256 points per audio cycle. Fundamental power is squared peak fundamental voltage divided by 16 Ω. Total AC power uses the variance divided by 8 Ω. Harmonic distortion uses harmonics 2 to 10 relative to the fundamental. The total AC power includes ripple and other AC components.",
            "warm_start": "Run the exact CB-363 network to 4.6 s at 125 steps per audio period. Copy the named slow-node voltages at that mains phase into each comparison. Restart the guitar sine with a 4 ms ramp and keep the supply dynamic. Replay the unchanged original as a separate short-start control.",
            "last_four_power_differences_W": [power_difference(steps[-1], i) for i in range(4)],
            "last_two_mains_cycles_power_change_W": {
                n: paired[n, steps[-1]][-1]["speaker"]["fundamental_W"] - paired[n, steps[-1]][-2]["speaker"]["fundamental_W"]
                for n in ("reference", "mable")},
            "coarse_to_fine_change_in_power_difference_W": power_difference(steps[-1], -1) - power_difference(steps[0], -1),
            "short_original_minus_archived_W": short["fundamental_W"] - archived["power_W"],
            "short_original_minus_archived_THD_percentage_points": short["harmonics_2_to_10_pct"] - archived["distortion_pct"],
            "limits": "Individual powers are still settling. Use the matched difference to compare the circuits. The absolute result cannot establish the original ±0.025 W level-matching tolerance.",
        },
        "reference_archive": RATED.name, "reference_archive_deck_sha256": archive["deck_sha256"],
        "reference_archive_final_W": archived["power_W"], "reference_archive_THD_pct": archived["distortion_pct"],
        "limits": "One nominal 1 kHz playing condition. Physical transformer ratio, copper, inductance, magnetic losses and saturation, switching residual, reactive loudspeaker, spring sound and actual supply or amplifier performance remain open.",
        "warm_state_V": volts, "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in sources},
        "original_warm_control": control, "runs": runs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=5, metavar="FILE", help="SiC, US1G, BAV199, US1M, TLV9152")
    parser.add_argument("--warm-state", type=Path, help="Previously archived settled rail voltages in JSON")
    parser.add_argument("--seconds", type=float, default=.24)
    parser.add_argument("--steps", type=int, nargs="+", default=[128, 256])
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.seconds < .1 or abs(args.seconds*50-round(args.seconds*50)) > 1e-8:
        parser.error("Use at least five whole 50 Hz mains cycles")
    if len(set(args.steps)) < 2 or min(args.steps) < 32:
        parser.error("Use at least two distinct resolutions of 32 or more steps per audio period")
    original = rated_network(args.models)
    saved = read(args.warm_state) if args.warm_state else None
    if saved and "warm_state_V" in saved:
        saved = saved["warm_state_V"]
    volts = {n: saved[n] for n in SLOW_NODES} if saved else warm_rails(original)
    variants = {k: warm_source(d, volts) for k, d in networks(args.models, original).items()}
    jobs = [(k, d, args.seconds, step) for (k, d), step in itertools.product(variants.items(), args.steps)]
    jobs.append(("archived_warm_control", warm_source(original, volts), args.seconds, max(args.steps)))
    with ProcessPoolExecutor(max_workers=min(4, len(jobs))) as pool:
        rows = list(pool.map(run_case, jobs))
    out = report(rows[:-1], rows[-1], volts, args.models)
    args.output.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
