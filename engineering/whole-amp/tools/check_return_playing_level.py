"""Measure the full-level receiver waveform with an averaged source and a switched bridge."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_return_bridge_pulse import SIM
from check_return_bridge_waveform import change, sp
from return_playing_stimulus import AUDIO_US, bridge_legs, conditions, fixture, pwl


def drive_deck(base, peak, cycles, switched):
    waves = bridge_legs(cycles * AUDIO_US, 0, peak) if switched else None
    for index, leg in enumerate(("p", "n")):
        node = "src" + leg
        source = "Vtest" + leg
        polarity = (1, -1)[index]
        if switched:
            drive = pwl(source, node, waves[index])
        else:
            voltage = f"7.5+({polarity * peak / 2:.12g})*min(time/100u,1)*sin(2*pi*20000*time)"
            drive = f"Bavg{leg} {node} 0 V={voltage}"
        original = f"{source} {node} 0 DC 0 AC {polarity / 2}"
        base = change(base, original, drive)
    return base


def read_control(deck, cycles, step, method):
    stop = cycles * AUDIO_US
    sp.load(deck)
    try:
        sp.cmd(f"option itl4=300 method={method}")
        sp.cmd("save v(fx_return) v(srcp) v(srcn)")
        sp.cmd(f"tran {step}n {stop}u 0 {step}n")
        time = np.asarray(sp.vector("time")) * 1e6
        if not len(time) or time[-1] < stop - 1e-6:
            raise RuntimeError((time[-1] if len(time) else None, sp.logs[-5:]))
        receiver = np.asarray(sp.vector("v(fx_return)"))
        bridge = np.asarray(sp.vector("v(srcp)")) - np.asarray(sp.vector("v(srcn)"))
        assert all(np.isfinite(series).all() for series in (time, receiver, bridge))
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")

    # Integrate one audio period numerically on a uniform 0.5 ns grid.
    grid = np.arange(100000) * AUDIO_US / 100000
    kernel = np.exp(-2j * np.pi * grid / AUDIO_US)
    records = []
    for i in range(3, cycles):
        times = i * AUDIO_US + grid
        wave = np.interp(times, time, receiver)
        old = np.interp(times - AUDIO_US, time, receiver)
        diff = np.interp(times, time, bridge)
        records.append(dict(
            cycle=i + 1, bridge_fundamental_Vpk=abs(2 * np.mean(diff * kernel)),
            receiver_fundamental_Vpk=abs(2 * np.mean(wave * kernel)),
            receiver_peak_V=max(abs(wave)), last_cycle_difference_V=max(abs(wave - old))))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic", type=Path)
    parser.add_argument("diode", type=Path)
    parser.add_argument("--cache", type=Path, help="Directory containing individual completed control records")
    args = parser.parse_args()
    base = fixture(args.sic, args.diode)
    tone, _ = conditions()
    peak = tone["drive_Vpk"]
    sp.load(base)
    try:
        sp.cmd("ac lin 1 20k 20k")
        gain = complex(sp.vector("v(fx_return)")[-1])
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")

    trials = (("average", peak, 18, 40., False, "trap"), ("nominal", peak, 13, 20., True, "trap"),
              ("nom10", peak, 13, 10., True, "gear"), ("stress20", 1.52, 13, 20., True, "gear"),
              ("stress10", 1.52, 13, 10., True, "gear"))
    rows = {}
    for name, amplitude, cycles, step, switched, method in trials:
        deck = drive_deck(base, amplitude, cycles, switched)
        cache = args.cache / f"{name}.json" if args.cache else None
        inputs = dict(switched=switched, integration=method, step_ns=step, command_peak_V=amplitude,
                      deck_sha256=sha256(deck.encode()).hexdigest())
        if cache and cache.is_file():
            row = json.loads(cache.read_text())
            assert all(row[k] == v for k, v in inputs.items()) and row["cycles"][-1]["cycle"] == cycles
        else:
            row = dict(**inputs, cycles=read_control(deck, cycles, step, method))
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(row, indent=2, allow_nan=False) + "\n")
        rows[name] = row
    result = dict(checkpoint="CB-399", hardware_verified=False, drive_from_CB387=tone,
                  healthy_deck_sha256=sha256(base.encode()).hexdigest(),
                  source_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in (
                      args.sic, args.diode, SIM/"return-fixed-equalizer.json", Path(__file__))},
                  direct_AC_transfer_V_per_V=[gain.real, gain.imag], direct_AC_receiver_Vpk=abs(gain) * peak,
                  trials=rows)
    (SIM / "return-playing-level.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
