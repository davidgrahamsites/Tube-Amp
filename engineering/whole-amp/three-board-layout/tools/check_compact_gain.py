"""Replay the compact Main feedback circuit with vendor models in the loaded PA test fixture."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
from unittest.mock import patch

import check_pa_hold_up as collapse
import check_pa_input_clamps as pa

ARMS = ("RF1", "RF2", "RG", "RGDC")
VALUES = {"prior": (24000, 24000, 2550, 9530),
          "36k": (36000, 36000, 3830, 14300),
          "71k5": (71500, 71500, 7500, 28700)}
original_corner = pa.capacitor_corner


def change_arm(deck, name, factor):
    line, = (entry for entry in deck.splitlines() if entry.startswith(name + " "))
    prefix, resistance = line.rsplit(" ", 1)
    return pa.replace_line(deck, line, f"{prefix} {float(resistance) * factor:.9g}")


def simulate(job):
    kind, names, profile, frequency, direction, capacitance, site = job
    models = tuple(Path(path) for path in names)
    def corner(deck, leakage, sign, original_cap, bottom, spread):
        deck = original_corner(deck, leakage, sign, capacitance, bottom, spread)
        for arm, new, old in zip(ARMS, VALUES[profile], VALUES["prior"]):
            deck = change_arm(deck, arm, new / old)
        return deck
    with patch.object(pa, "capacitor_corner", corner):
        if kind == "audio":
            row = pa.measure((*models, True, 2, "both", 300, frequency),
                             capacitor=(10, direction, capacitance, 267, .02515))
            assert row["complete"]
        else:
            row = collapse.measure((models, site, 0, frequency, direction))
            row["feedback_uF"] = capacitance
    return {"case": kind, "profile": profile, **row}


def dc_faults(models, profile):
    rows = []
    for rail in (300, 350):
        source = pa.build((*models, True, 2, "both", rail, 1000))
        source = pa.replace_line(source, "VINPUT input6 0 dc 0 ac 1 SIN(0 1.35 1000)", "VINPUT input6 0 0")
        for direction in (-1, 1):
            base = original_corner(source, 10, direction, 12.5, 267, .02515)
            for arm, new, old in zip(ARMS, VALUES[profile], VALUES["prior"]):
                base = change_arm(base, arm, new / old)
            for branch in ("normal", "RB1", "RB2", *ARMS, "C923", "output"):
                states = ("intact",) if branch == "normal" else ("rail", "ground") if branch == "output" else ("open", "short")
                for state in states:
                    deck = base
                    if branch == "output":
                        deck = pa.replace_line(deck, "VCHIP raw preout 0", f"VSTUCK preout 0 {rail if state == 'rail' else 0}")
                    elif branch == "C923":
                        line, = (s for s in deck.splitlines() if s.startswith("RCGLOSS "))
                        deck = pa.replace_line(deck, line, "RFAULT cg 0 1m" if state == "short" else "RFAULT cg cap_internal 1e12")
                    elif branch != "normal":
                        line, = (s for s in deck.splitlines() if s.startswith(branch + " "))
                        deck = pa.replace_line(deck, line, line.rsplit(" ", 1)[0] + (" 1m" if state == "short" else " 1e12"))
                    sp = pa.pedal.gain.sp
                    sp.load(deck)
                    sp.cmd("op")
                    powers = {}
                    for arm in ARMS:
                        if branch == arm:
                            continue
                        line, = (s for s in deck.splitlines() if s.startswith(arm + " "))
                        _, first, second, resistance = line.split()
                        def voltage(node):
                            return 0. if node == "0" else float(sp.vector(f"v({node})")[0])
                        powers[arm] = (voltage(first) - voltage(second))**2 / float(resistance)
                    assert all(math.isfinite(value) for value in powers.values())
                    rows.append(dict(profile=profile, rail_V=rail, direction=direction, branch=branch, state=state,
                                     surviving_resistor_W=powers, deck_sha256=sha256(deck.encode()).hexdigest()))
                    sp.cmd("destroy all")
    return rows


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for model in ("sic", "us1g", "bav199"):
        parser.add_argument(model, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    models = (args.sic, args.us1g, args.bav199)
    jobs = [("audio", models, profile, hz, sign, cap, None)
            for profile, hz, sign, cap in product(VALUES, (20, 1000, 20000), (-1, 1), (11.25, 13.75))]
    jobs += [("collapse", models, profile, us, sign, 12.5*(1+.1*sign), site)
             for profile, site, us, sign in product(("36k","71k5"), ("shared","pin_only"), (8, 1000), (-1, 1))]
    with ProcessPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(simulate, jobs))
    dc = [row for profile in ("36k", "71k5") for row in dc_faults(models, profile)]
    args.output.write_text(json.dumps(dict(ambient_C=85, cap_nominal_uF=12.5, cap_loss_ohm=2.83,
        assumed_leakage_uA=10, profiles_ohm=VALUES, arm_order=ARMS,
        model_hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in models},
        loaded_tests=results, dc_faults=dc),indent=2)+"\n")
