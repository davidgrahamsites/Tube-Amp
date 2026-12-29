"""Measure voltage between the two leads of each capacitor in the published 8-ohm audio fixture."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
AMP = HERE.parents[1] / "whole-amp"
sys.path.insert(0, str(AMP / "tools"))
from check_hammond_feedback_windings import with_winding
from check_instrument_power_transfer import full_audio_deck
from check_loaded_return_mix import change
import spice_runtime as spice

PINS = {
    "C2": ("cl_p1", "cl_treble_top"), "C9": ("dr_gain_w", "dr_g2"),
    "C15": ("dr_cf", "dr_treble_top"), "C22": ("pi_p1", "pi_p2"),
}


def diff(a, b):
    return np.array(spice.vector(f"v({a})")) - np.array(spice.vector(f"v({b})"))


def sample(deck, mv, step_us):
    driven = change(deck, "Vpickup PICKUP 0 DC 0 AC 0.001",
                    f"Vpickup PICKUP 0 DC 0 SIN(0 {mv / 1000:.12g} 1000)")
    spice.load(driven)
    try:
        spice.cmd("op")
        idle = {ref: float(diff(*pins)[-1]) for ref, pins in PINS.items()}
        spice.cmd(f"tran {step_us}u 55m 0 {step_us}u")
        time = np.array(spice.vector("time"))
        assert abs(time[-1] - 0.055) < 1e-9
        speaker = np.array(spice.vector("v(speaker)"))
        # Use common endpoints, even when the solver places a step between clock marks.
        start = .045
        inner = (time > start) & (time < .055)
        times = np.r_[start, time[inner], .055]
        wave = np.interp(times, time, speaker)
        power = float(np.trapezoid(wave**2 / 8.0, times) / (times[-1] - times[0]))
        limits = {}
        for ref, pins in PINS.items():
            volts = np.interp(times, time, diff(*pins))
            limits[ref] = {"idle_V": idle[ref], "min_V": float(min(volts)), "max_V": float(max(volts))}
        return {"pickup_mVpk": mv, "max_step_us": step_us, "speaker_W": power, "capacitors": limits}
    finally:
        spice.cmd("destroy all")
        spice.cmd("remcirc")


def switch_to_dirty(deck):
    # The native K2 clean and dirty net pairs are already present in the full audio fixture.
    deck = change(deck, "RK1A INPUT_STOP CL_IN .05", "RK1A INPUT_STOP DR_IN .05")
    deck = change(deck, "RK1B DR_G2 0 .05", "RK1B CL_G2 0 .05")
    contacts = [line for line in deck.splitlines() if line.startswith("Rk2_")]
    assert len(contacts) == 4
    for line in contacts:
        head, value = line.rsplit(" ", 1)
        deck = change(deck, line, head + " " + {".05": "1T", "1T": ".05"}[value])
    return deck


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    model_source = parser.add_mutually_exclusive_group(required=True)
    model_source.add_argument("--powered-base", type=Path, help="Reuse the powered hot-copper replay deck")
    model_source.add_argument("--models", nargs=4, type=Path, metavar=("SIC", "US1G", "BAV199", "US1M"))
    args = parser.parse_args()
    sim = AMP / "simulation"
    original = json.loads((sim / "instrument-power-transfer.json").read_text())
    winding = json.loads((sim / "hot-rated-protection-nominal-high.json").read_text())["winding"]
    if args.powered_base:
        base = args.powered_base.read_text()
    else:
        from check_output_load_response import baseline, replay_winding
        powered_cases = json.loads((sim / "preamp-winding-restart.json").read_text())["rows"]
        powered, = (r for r in powered_cases if r["mains_V"] == 220 and r["params"]["preload_ohm"] == 96900)
        with TemporaryDirectory() as scratch:
            netlist = str(Path(scratch) / "main.xml")
            subprocess.run([baseline.amp.loop.CLI, "sch", "export", "netlist", "--format", "kicadxml",
                            "-o", netlist, str(baseline.amp.BOARD)], check=True)
            base = replay_winding(powered, "hot_copper", tuple(map(str, args.models)), netlist,
                                  lambda deck, *_: deck)["trace"]
    deck = full_audio_deck(base, original["held_idle_rails_V"])
    deck = with_winding(deck, winding, original["copper_multiplier"])
    deck = change(deck, "RLOAD SPEAKER 0 8", "Vjack SPEAKER jack_resistor 0\nRLOAD jack_resistor 0 8")
    digest = sha256(deck.encode()).hexdigest()
    assert digest == next(r["full_audio_deck_sha256"] for r in original["taps"] if r["tap_ohm"] == 8)
    rows = {}
    for channel, case, mv in [("clean", deck, 7.4), ("dirty", switch_to_dirty(deck), .49)]:
        for _ in range(5):
            coarse = sample(case, mv, 4)
            if abs(coarse["speaker_W"] - 25) < .06:
                break
            mv *= (25 / coarse["speaker_W"]) ** .65
        fine = sample(case, mv, 2)
        assert abs(fine["speaker_W"] - 25) < .12, (channel, fine)
        rows[channel] = {"4us": coarse, "2us": fine}
    out = {"source_deck_sha256": digest, "rails_V": original["held_idle_rails_V"],
           "frequency_Hz": 1000, "load_ohms": 8, "window_ms": [45, 55], "pin_order": PINS, "rows": rows,
           "scope": "Hot fixed rails, normalled dry return, each channel at about 25 W. Simulation only. No cold startup, cutoff fault or physical voltage measurement."}
    args.output.write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
