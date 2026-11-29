"""Start U4 into the Power and Control bypass, coil and 5 V branch models."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from check_u4_foldback import HERE, MODEL_HASHES, VENDOR, make_deck, solve_deck


def cases():
    for mode, source, cap, guard_knee in product(
        ("original", "linear"), (16.17763659047084, 16.25), (80, 120), (0.25, 11.4)
    ):
        yield mode, source, cap, guard_knee, 0.10, 0.5, 25
    for mode, guard_knee, temp in product(("original", "linear"), (0.25, 11.4), (25, 98)):
        yield mode, 16.25, 120, guard_knee, 0.30, 2, temp


def build(case, library):
    mode, source, cap, guard_knee, wire_r, wire_l, temp = case
    baseline = ("low_slow", 0.3598, temp, mode, 0.1, "proportional", 0, False)
    deck, probes = make_deck(baseline, library)
    # Keep U4's local output capacitor. Put the board parts beyond the harness impedance.
    # Bus and local references use one loop R and L in the outgoing leg.
    budget = json.loads((HERE.parent / "results/electronic-fuse-startup.json").read_text())
    assert abs(budget["normal_demand_A"] - baseline[1]) < 1e-10
    raw_original = "0.000105 16.17763659047084)"
    assert deck.count(raw_original) == 1
    deck = deck.replace(raw_original, f"0.000105 {source})")
    old_load = "Bload res 0 I=0.3598*limit(V(res)/11.4,0,1)"
    assert deck.count(old_load) == deck.count("Vshort res faultload 0") == 1
    # Coil current is set by three worst-cold windings. The timing is a prescribed
    # operating transition. The two guard-current curves bracket an unitemized budget.
    loads = f"""Rwire res cable {wire_r}
Lwire cable bus {wire_l}u
C203 bus 0 .1u Rser=.02
C204 bus 0 {cap}u Rser=.06
R804 bus u5in 19.1
C205 u5in 0 .33u Rser=.02
B5load u5in 0 I=.159523*limit(V(u5in)/8,0,1)
Bguard bus 0 I=.146*limit(V(bus)/{guard_knee},0,1)
Rdivider bus 0 37.5k
Vcoil_cmd coils 0 PWL(0 0 .030 0 .0301 1)
Bcoils bus 0 I=V(coils)*V(bus)*3/701.015"""
    deck = deck.replace(old_load, loads).replace("Vshort res faultload 0", "Vshort bus faultload 0")
    measures = dict(
        bus_pre="FIND V(bus) AT=.049", bus_post="FIND V(bus) AT=.139",
        u5_floor="MIN V(u5in) FROM=.035 TO=.049", bus_short="AVG V(bus) FROM=.09 TO=.103",
        pre_coil="FIND V(bus) AT=.0299", input_after="FIND V(inp) AT=.139",
        peak_switch="MAX I(Vs1m)",
    )
    pos = deck.rindex(".end")
    deck = deck[:pos] + ".save V(bus) V(u5in)\n" + "".join(f".meas tran {k} {v}\n" for k, v in measures.items()) + deck[pos:]
    probes.update(measures)
    return deck, probes


def run(case, args):
    deck, probes = build(case, args.library)
    row = dict(zip(("mode", "raw_V", "C204_uF", "guard_knee_V", "loop_ohm", "loop_uH", "temp_C"), case),
               deck_sha256=sha256(deck.encode()).hexdigest())
    return solve_deck(deck, probes, args.executable, row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--library", type=Path, default=VENDOR)
    parser.add_argument("--executable", default="/Applications/LTspice.app/Contents/MacOS/LTspice")
    options = parser.parse_args()
    assert {n: sha256((options.library / n).read_bytes()).hexdigest() for n in MODEL_HASHES} == MODEL_HASHES
    with ThreadPoolExecutor(options.workers) as pool, options.output.open("w", buffering=1) as out:
        for result in pool.map(lambda case: run(case, options), cases()):
            print(json.dumps(result), file=out)
