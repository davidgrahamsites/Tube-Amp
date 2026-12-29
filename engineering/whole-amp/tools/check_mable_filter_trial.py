"""Compare practical return filters on the Mable half winding at one common 1 kHz level."""
import argparse
import json
from hashlib import sha256
from math import log10, sqrt

import numpy as np

from check_loaded_return_mix import change, netlist, sp
from check_return_bridge_gain_trim import CAP, FEEDBACK, set_gain
from check_return_bridge_waveform import LEG_R, SIM
from check_return_equalizer_trim import assemble
from check_return_filter_fitted import levels
from check_return_spring_level import run_waveform, signal_source
from check_return_upper_band import simulate
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import apply_parts, model_paths, nominal_parts


POINTS = (43.65, 61.74, 82.41, 440, 1000, 5000, 8000, 10000, 16000, 20000)
SWEEPS = ((201, 43.65, 10000), (201, 10000, 20000), *((1, hz, hz) for hz in POINTS))
PAD = """Rpadtop low pad 43.2k
Rpadlow pad 0 5.11k
Cpad pad 0 2.7n
Ceqchip pad signal 1.5u"""
LOWPASS = """Veqsense eqv pos15 0
Requpper eqv eqref 22k
Reqlower eqref 0 22k
Ceqref eqref 0 47u
Xmid eqref eqmid eqv 0 eqmid TLV9152
Ccouple low acin 2.2u
Rtop acin pad 43.2k
Rbottom pad eqmid 5.11k
Rlp1 pad sumlp 5.49k
Rlp2 sumlp pluslp 10k
Clpfb sumlp eq2_out 1.5n
Clpg pluslp eqmid 820p
Xfilter pluslp eq2_out eqv 0 eq2_out TLV9152
Ceqchip eq2_out signal 1.5u"""
MIDPOINT_START = ".nodeset v(eqref)=7.5 v(eqmid)=7.5 v(acin)=7.5 v(pad)=7.5 v(sumlp)=7.5 v(pluslp)=7.5 v(eq2_out)=7.5"


def trial_decks(models, winding):
    base = assemble(models, 91)
    base = apply_parts(base, nominal_parts(base, CAP))
    replacements = {
        "Rlowcopper": winding["low_r_ohm"], "Rhighcopper": winding["high_r_ohm"],
        "Lmag": winding["assumed_low_H"], "Lleak": winding["leakage_low_uH"] * 1e-6,
        "Eturns": winding["ratio"], "Fload": winding["ratio"],
    }
    for component, value in replacements.items():
        line, = (s for s in base.splitlines() if s.startswith(component + " "))
        base = change(base, line, line.rsplit(" ", 1)[0] + f" {value:.16g}")
    original_filter = base[base.index("Veqsense "):base.index("\nReqchip ")]
    original_nodes, = (s for s in base.splitlines() if s.startswith(".nodeset v(eqmid)"))
    result = {"two_stage": base}
    for name, circuit, nodes in (("passive", PAD, "* Passive filter has no midpoint"),
                                 ("one_stage", LOWPASS, MIDPOINT_START)):
        result[name] = change(base.replace(original_filter, circuit, 1), original_nodes, nodes)
    return result


def low_level_gain(deck):
    sp.load(deck)
    try:
        sp.cmd("op")
        sp.cmd("ac lin 1 1000 1000")
        return abs(complex(sp.vector("v(fx_return)")[-1]) / complex(sp.vector("v(pedal)")[-1]))
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def strong_tone(deck, hz, limits):
    deck = change(deck, "VINPUT pedal 0 DC 0 AC 1", signal_source("pedal", hz, 1.35))
    nodes = ("fx_return", "srcp", "srcn", "legp", "legn", "low", "eq2_out")
    ts, waves, actual, solver = run_waveform(deck, hz, 1 / (hz * 1200), nodes)
    grid = (17 + np.arange(8192) / 8192) / hz
    cycle = {n: np.interp(grid, ts, y) for n, y in waves.items()}
    bridge = cycle["srcp"] - cycle["srcn"]
    watts = sum(cycle["src" + side] * (cycle["src" + side] - cycle["leg" + side]) / LEG_R
                for side in ("p", "n"))
    measured = levels(ts, waves["fx_return"], hz)
    fundamental = measured["fundamental_Vpk"]
    return dict(Hz=hz, JR1=measured, reference_window_Vpk=limits,
                inside_level_window=limits[0] <= fundamental <= limits[1],
                ideal_bridge_peak_V=float(np.max(np.abs(bridge))), mean_bridge_output_W=float(np.mean(watts)),
                filter_output_min_max_V=[float(np.min(cycle["eq2_out"])), float(np.max(cycle["eq2_out"]))],
                solver=solver, deck_sha256=fixture_hash(actual))


def capacitor_limits(deck, reference):
    # Sorting just these two timing capacitors is the one open tolerance decision for this trial.
    checks = []
    for fraction in (.05, .02):
        for feedback_scale in (1-fraction, 1+fraction):
            for ground_scale in (1-fraction, 1+fraction):
                changed = change(deck, "Clpfb sumlp eq2_out 1.5n",
                                 f"Clpfb sumlp eq2_out {1.5 * feedback_scale:.8g}n")
                changed = change(changed, "Clpg pluslp eqmid 820p",
                                 f"Clpg pluslp eqmid {820 * ground_scale:.8g}p")
                h = simulate((changed, SWEEPS))
                diff = {hz: 20 * log10(abs(h[hz]/reference[hz])) for hz in h}
                checks.append(dict(cap_tolerance_pct=100*fraction,
                                   feedback_pF=1500*feedback_scale, ground_pF=820*ground_scale,
                                   dB_at_1k=diff[1000], dB_at_10k=diff[10000], dB_at_20k=diff[20000],
                                   max_abs_through_10k_dB=max(abs(v) for hz,v in diff.items() if hz<=10000),
                                   max_abs_through_20k_dB=max(map(abs, diff.values()))))
    return checks


def muted(deck):
    deck = change(deck, "RMUTE wetmute 0 1T", "RMUTE wetmute 0 .05")
    return change(deck, "Rfinal WET_AC 0 1T", "Rfinal WET_AC 0 .05")


def run(files):
    models = model_paths(files)
    basis = json.loads((SIM / "mable-return-gain-trim.json").read_text())
    limits = json.loads((SIM / "return-filter-parts.json").read_text())["target_Vpk"]
    target = basis["bench_start"]["reduced_level_JR1_target_Vrms"]
    decks = trial_decks(models, basis["model"])
    refs = {}
    for state in ("active", "muted"):
        deck = netlist(models.sic, models.diode, 6600, 42.26, 0, 0, state, 1000)
        deck = change(deck, "RBLEED port 0 1meg", "RBLEED port 0 680k")
        refs[state] = simulate((deck, SWEEPS))
    result = {}
    for name, base in decks.items():
        start = basis["Mable_targets"]["midpoint"]["required_ground_leg_ohm"]
        gain = (1 + FEEDBACK/start) * target * sqrt(2) / (0.1 * low_level_gain(set_gain(base, start, 20)))
        leg = FEEDBACK / (gain - 1)
        deck = set_gain(base, leg, 20)
        calibration = low_level_gain(deck) * .1 / sqrt(2)
        if abs(calibration - target) > .001:
            raise ValueError(f"{name}: calibration outside 1 mV")
        row = dict(trimmer_ohm=leg-4990, low_level_JR1_Vrms=calibration, deck_sha256=fixture_hash(deck))
        for state, circuit in (("active", deck), ("muted", muted(deck))):
            h = simulate((circuit, SWEEPS))
            errors = {hz: 20 * log10(abs(h[hz] / refs[state][hz])) for hz in sorted(h)}
            row[state] = dict(points_dB={str(hz): errors[hz] for hz in POINTS},
                              max_abs_guitar_to_10k_dB=max(abs(v) for hz,v in errors.items() if hz<=10000),
                              max_abs_to_20k_dB=max(map(abs, errors.values())))
            if state == "active":
                row["graph"] = list(errors.items())
        if name == "one_stage":
            row["spring_active_timing_cap_limits"] = capacitor_limits(deck, refs["active"])
            row["strong_1p35Vpk"] = [strong_tone(deck, hz, limits[str(hz)]) for hz in (1000, 20000)]
        result[name] = row
    source_names = ("mable-return-gain-trim.json", "return-filter-parts.json")
    return dict(checkpoint="CB-495", hardware_verified=False, winding=basis["model"],
                source_sha256={name: sha256((SIM/name).read_bytes()).hexdigest() for name in source_names},
                capacitor_screen="Four extreme pairs at each stated tolerance on 1.5 nF and 820 pF, spring on, same nominal trimmer. All other parts and winding parameters fixed.",
                input="100 Ω pedal source with 500 pF cable. Set level once with spring active at 1 kHz and 0.100 V peak at the source. Preserve the same trim with the spring muted.",
                comparison="20 log10 of candidate JR1/J4 divided by the original JR1/J4 at the same frequency and reverb setting. The upper stress tone has its own original strong-signal voltage window.",
                limits="Nominal Mable model and nominal filter components. Average 20 dB bridge; finite rail clipping, PWM residual, magnetic saturation, core loss, tube amp safety and installed stability are not established by this calculation.",
                low_level_target_Vrms=target, rows=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=3, metavar="FILE", help="SiC MOSFET, protection diode, TLV9152 model files in that order")
    args = parser.parse_args()
    receipt = run(args.models)
    (SIM/"mable-filter-trial.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
