"""Locate the voltage left at the receiver after a playing-fault command."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_return_bridge_pulse import SIM
from check_return_playing_fault import window
from check_return_playing_matrix import DRIVE_VPK, PREFAULT_CYCLES, TAIL_US
from check_return_bridge_waveform import change, sp
from return_playing_stimulus import fixture, playing_deck


def gate_deck(base, phase, sign, width, rise_ns, shift_ns):
    deck, onset, stop, timing = playing_deck(
        base, phase, sign, width, TAIL_US, onset_cycles=PREFAULT_CYCLES, amplitude=DRIVE_VPK)
    old_time = onset + timing["command_us"]
    command = old_time + shift_ns / 1000
    for suffix in ("", "B20"):
        source = f"Vctl13{suffix} cmd13{suffix} island13{suffix} PWL(0 -18"
        original = f"{source} {old_time:.12f}u -18 {old_time + .1:.12f}u 0)"
        revised = f"{source} {command:.12f}u -18 {command + rise_ns/1000:.12f}u 0)"
        deck = change(deck, original, revised)
    return deck, command, stop


def run(job, *, width=8., command_shift_ns=0.):
    base, phase, sign, rise_ns, step = job
    deck, command, stop = gate_deck(base, phase, sign, width, rise_ns, command_shift_ns)
    keys = ["fx_return"]
    for tag in ("", "b20"):
        keys.extend(node + tag for node in ("gate13", "island13", "ret13", "plus18", "minus18", "rail18"))
    sp.load(deck)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save " + " ".join(f"v({k})" for k in keys))
        sp.cmd(f"tran {step}n {stop:.12f}u 0 {step}n")
        times = 1e6 * np.asarray(sp.vector("time"))
        assert times[-1] >= stop - 1e-6, (times[-1], sp.logs[-5:])
        volts = {k: np.asarray(sp.vector(f"v({k})")) for k in keys}
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    samples = []
    for delay in (0, 50, 75, 100, 110, 120, 150, 200, 500, 1000, 3000):
        at = command + delay / 1000
        rx = float(np.interp(at, times, volts["fx_return"]))
        islands = []
        for tag in ("", "b20"):
            gate, source, ret, drain, negative, rail = (
                float(np.interp(at, times, volts[k + tag])) for k in
                ("gate13", "island13", "ret13", "plus18", "minus18", "rail18"))
            islands.append(dict(gate_source_V=gate-source, drain_source_V=drain-source,
                                terminal_current_A=ret/.47, ballast_current_A=(source-rail)/3.3,
                                high_diode_V=max(rx,ret)-drain, low_diode_V=negative-min(rx,ret)))
        _, wave = window(times, volts["fx_return"], at, stop)
        samples.append(dict(after_command_ns=delay, receiver_V=rx, islands=islands,
                            peak_from_here_to_stop_V=float(max(abs(wave)))))
    return dict(phase_deg=phase, polarity=sign, width_us=width, command_rise_ns=rise_ns, step_ns=step,
                command_shift_ns=command_shift_ns, command_us=command,
                deck_sha256=sha256(deck.encode()).hexdigest(), reached_us=float(times[-1]), samples=samples)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sic", type=Path)
    cli.add_argument("diode", type=Path)
    cli.add_argument("--seed", type=Path, help="Previously completed diagnostic receipt")
    args = cli.parse_args()
    base = fixture(args.sic, args.diode)
    requested = [(phase, sign, rise, 10) for phase, sign in ((90, -1), (270, 1)) for rise in (100, 50)]
    requested.extend([(90, 1, 50, 10), (90, 1, 50, 5)])
    results = {}
    if args.seed:
        prior = json.loads(args.seed.read_text())
        assert prior["command_Vpk"] == DRIVE_VPK
        for row in prior["rows"]:
            key = (row["phase_deg"], row["polarity"], row["command_rise_ns"], row["step_ns"])
            if key not in requested:
                continue
            deck, _, stop = gate_deck(base, key[0], key[1], 8., key[2], 0.)
            assert row["deck_sha256"] == sha256(deck.encode()).hexdigest() and row["reached_us"] >= stop-1e-6
            results[key] = row
    with ProcessPoolExecutor(max_workers=3) as pool:
        pending = {pool.submit(run, (base, *key)): key for key in requested if key not in results}
        for future in as_completed(pending):
            results[pending[future]] = future.result()
    result = dict(checkpoint="CB-399", hardware_verified=False, command_Vpk=DRIVE_VPK,
                  time_origin="Start of imposed island command", scope="Edge sensitivity at two audio phases.",
                  driver_data="https://www.littelfuse.com/assetdocs/littelfuse-integrated-circuits-ixd-609si-datasheet?assetguid=6f14d7e3-0685-4560-ad55-d5d2783029b5",
                  rows=[results[k] for k in requested])
    (SIM/"return-playing-shunts.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
