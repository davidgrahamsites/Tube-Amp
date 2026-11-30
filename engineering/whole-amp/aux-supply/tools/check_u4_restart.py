"""Replay a bus short followed by a programmed raw-rail dip and recovery."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

from check_u4_independent_shutdown import CASES, HIGH, make_deck, solve_deck

CASES_RESTART = [(raw, floor, ramp) for floor, ramp in [(0, 5), (5, 5), (1.5, 5), (0, 50)]
                 for raw in (16.25, HIGH)]
PROBES = {
    "before_bus": "MIN V(bus) FROM=.150 TO=.179",
    "before_B": "MAX V(latchB) FROM=.150 TO=.179",
    "tripped_B": "MIN V(latchB) FROM=.370 TO=.395",
    "tripped_bus": "MAX V(bus) FROM=.370 TO=.395",
    "B_vdd_low": "MIN V(vddB) FROM=.47 TO=.525",
    "B_latch_low": "MIN V(latchB) FROM=.47 TO=.525",
    "restart_B": "MAX V(latchB) FROM=.92 TO=.95",
    "restart_bus_min": "MIN V(bus) FROM=.92 TO=.95",
    "restart_bus_max": "MAX V(bus) FROM=.92 TO=.95",
    "restart_shdn": "MIN V(efpin) FROM=.92 TO=.95",
    "restart_enable": "MIN V(enable) FROM=.92 TO=.95",
    "restart_raw": "MIN V(rawc) FROM=.92 TO=.95",
}


def restart_deck(job):
    raw, floor, ramp = job
    if CASES[0][-1] != "wire_A_open":
        raise ValueError("Restart fixture requires an open A shutdown conductor.")
    deck, _ = make_deck((raw, *CASES[0]))
    deck = deck[:deck.index(".meas tran")]
    source = next(line for line in deck.splitlines() if line.startswith("Vraw "))
    edge_s = ramp / 1000
    profile = (f"Vraw raw 0 PWL(0 0 .0001 0 {0.0001 + edge_s:.7f} {raw} .400 {raw} "
               f".460 {floor} .530 {floor} {0.530 + edge_s:.7f} {raw})")
    if deck.count(".tran 0 .55 0 10u") != 1:
        raise ValueError("Base transient settings changed.")
    deck = deck.replace(source, profile).replace(".tran 0 .55 0 10u", ".tran 0 .96 0 10u")
    return deck + ".save V(rawc)\n" + "".join(f".meas tran {k} {v}\n" for k, v in PROBES.items()) + ".end\n"


def simulate(job, executable):
    deck = restart_deck(job)
    row = dict(zip(("raw_V", "floor_V", "restart_ramp_ms"), job))
    row["deck_sha256"] = sha256(deck.encode()).hexdigest()
    return solve_deck(deck, PROBES, executable, row)


def verify(rows):
    cases = set(CASES_RESTART)
    for row in rows:
        job = row["raw_V"], row["floor_V"], row["restart_ramp_ms"]
        cases.remove(job)
        correct = row["completed"] and row["deck_sha256"] == sha256(restart_deck(job).encode()).hexdigest()
        correct &= row["before_bus"] > 11.9 and row["before_B"] == 0
        correct &= row["tripped_B"] > .99 and abs(row["tripped_bus"]) < .01
        correct &= abs(row["restart_raw"] - job[0]) < .1 and abs(row["B_vdd_low"] - job[1]) < .1
        if job[1] == 5:
            correct &= min(row["B_latch_low"], row["restart_B"]) > .99
            correct &= row["restart_shdn"] < .8 and abs(row["restart_bus_max"]) < .01
        else:
            correct &= row["B_latch_low"] == row["restart_B"] == 0
            correct &= row["restart_shdn"] > 2 and row["restart_bus_min"] > 11.9
        if not correct:
            raise ValueError(f"Unexpected response or deck: {job}")
    if cases:
        raise ValueError(f"Missing restart cases: {cases}")


def receipt(rows):
    verify(rows)
    return {
        "basis": "CB-179 with A wire open. B powered ahead of the eFuse. Both initial and restart rises use the specified ramp time.",
        "cycle": "Short at 180 ms for 175 ms. After B trips, raw falls from 400 to 460 ms, holds until 530 ms, then rises. Observe 920 to 950 ms.",
        "model_limits": "Raw voltage is imposed. The supervisor model clears its latch on undervoltage (keep=0). No capacitor discharge interval, real reset threshold, mains off-time, or HV rearm is established.",
        "hardware_verified": False,
        "runs": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    parser.add_argument("--executable", default="/Applications/LTspice.app/Contents/MacOS/LTspice")
    args = parser.parse_args()
    if args.verify:
        verify(json.loads(args.verify.read_text())["runs"])
    else:
        with ThreadPoolExecutor(2) as pool:
            rows = list(pool.map(lambda job: simulate(job, args.executable), CASES_RESTART))
        args.output.write_text(json.dumps(receipt(rows), indent=2) + "\n")
