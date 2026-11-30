"""Test separate U4 ENABLE and upstream TPS26630 SHDN paths on the loaded 12 V supply."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
from pathlib import Path

from check_u4_pulse_memory import DIODE, HIGH, MODEL_HASHES, TI_MODEL, TI_SHA, VENDOR, solve_deck, split_deck

CASES = (
    (175, 0, 1, "slow", "wire_A_open"),
    (175, 0, 1, "slow", "wire_B_open"),
    (25, 0, 1, "fast", "none"),
    (175, 0, 1, "slow", "both_wires_open"),
    (175, 0, 1, "slow", "tap_downstream_A_open"),
    (25, 6, 4, "slow", "cap_A_short"),
    (8, 1, 18, "slow", "cap_B_short"),
    (175, 0, 1, "slow", "decoupler_A_short"),
    (175, 0, 1, "slow", "decoupler_B_short"),
    (175, 0, 1, "slow", "tap_downstream_A_open_POR_released"),
)
DIODE_SHA = "02fa139632be8876485863198d61fd3dddc077c9732c8d6565dd425709165ff8"
EXTRA_PROBES = {
    "first_fuse_end": "FIND V(egate) AT=.549",
    "upstream_output_end": "FIND V(eout) AT=.549",
    "efpin_end": "FIND V(efpin) AT=.549",
    "upstream_inhibited_s": "INTEG if(V(egate)<.5,1,0) FROM=.180 TO=.549",
    "min_B_vdd_after": "MIN V(vddB) FROM=.180 TO=.549",
    "max_bus_recovery_V": "MAX V(bus) FROM=.46 TO=.549",
}


def make_deck(job, library=VENDOR, reference=TI_MODEL, diode=DIODE):
    rail, on, off, count, timer, fault = job
    base_fault = fault if fault in {"cap_A_short", "cap_B_short", "decoupler_A_short"} else "none"
    deck, probes = split_deck((rail, on, off, count, timer, base_fault), library, reference, diode)
    deck = deck[:deck.index(".meas tran")]
    downstream = fault.startswith("tap_downstream_")
    drain_a = "adrain" if downstream or fault in {"wire_A_open", "both_wires_open"} else "enable"
    drain_b = "bdrain" if fault in {"wire_B_open", "both_wires_open"} else "efpin"
    edits = {
        "XSUP2 vdd2 sense 0 enable": f"XSUP2 vdd2 sense 0 {drain_a}",
        "XSUPB vddB senseB 0 enable": f"XSUPB vddB senseB 0 {drain_b}",
        "RK2 head kat2": "RK2 rawc kat2",
        "RvddB head vddB 4700": f"RvddB {'head' if downstream else 'rawc'} vddB 4700",
        "Bs1en s1en 0 V=if": "Bs1en s1en 0 V=if(V(egate)>.5,1,0)*if",
        "Bs1pass s1ii mid I=limit": "Bs1pass s1ii mid I=if(V(egate)>.5,1,0)*limit",
        "Bs1iq sin 0 I=limit": "Bs1iq sin 0 I=if(V(egate)>.5,1,.021/1.7)*limit",
    }
    for old, new in edits.items():
        if deck.count(old) != 1:
            raise ValueError(f"Unexpected base circuit at {old}")
        deck = deck.replace(old, new)
    if fault in {"decoupler_B_short", "tap_downstream_A_open_POR_released"}:
        supervisor = next(line for line in deck.splitlines() if line.startswith("XSUPB "))
        if supervisor.count("porlow=1") != 1:
            raise ValueError("Unknown supervisor power-on reset model")
        deck = deck.replace(supervisor, supervisor.replace("porlow=1", "porlow=0"))
    if fault == "decoupler_B_short":
        deck += "RfailB vddB 0 1m\n"
    deck += """* TPS26630 SHDN, internal open-circuit source 2.48 V and 10 uA short-current envelope.
Bvsh esource 0 V=limit(V(sin),0,2.48)
Rsh esource efpin 248k
Bstate ereq 0 V=if(V(efpin)>2,1,if(V(efpin)<.8,0,V(egate)))
Rstate ereq egate 1k
Cstate egate 0 2.164n
RopenA adrain 0 100Meg
RopenB bdrain 0 100Meg
.save V(egate) V(efpin) V(vddB) V(eout)
"""
    probes = {**probes, **EXTRA_PROBES}
    deck += "".join(f".meas tran {k} {v}\n" for k, v in probes.items()) + ".end\n"
    return deck, probes


def simulate(job, executable):
    deck, probes = make_deck(job)
    row = dict(zip(("raw_V", "on_ms", "off_ms", "count", "timer", "fault"), job))
    row["deck_sha256"] = sha256(deck.encode()).hexdigest()
    return solve_deck(deck, probes, executable, row)


def verify(rows):
    """Check each deck identity, stimulus, starting bus, trip and late recovery."""
    expected = {(rail, *case) for case in CASES for rail in (16.25, HIGH)}
    for row in rows:
        job = tuple(row[k] for k in ("raw_V", "on_ms", "off_ms", "count", "timer", "fault"))
        if job not in expected:
            raise ValueError(f"Duplicate or unexpected case: {job}")
        expected.remove(job)
        deck, probes = make_deck(job)
        if not row["completed"] or row["deck_sha256"] != sha256(deck.encode()).hexdigest():
            raise ValueError(f"Unverified deck: {job}")
        if not all(math.isfinite(row[k]) for k in probes):
            raise ValueError(f"Incomplete measurements: {job}")
        fault = row["fault"]
        if fault.startswith("tap_downstream_"):
            ok = row["bus_before_V"] < 1 and row["max_bus_recovery_V"] < 1
        else:
            ok = row["bus_before_V"] > 11.9 and row["latched_before"] == row["latchB_before"] == 0
            if fault == "both_wires_open":
                ok &= min(row["latchA"], row["latchB"], row["first_fuse_end"]) > .99
                ok &= row["enable_end"] > 2 and row["bus_end"] > 11.9
            elif fault == "none":
                ok &= row["trip_duration_s"] == 0 and row["bus_end"] > 11.9
            else:
                ok &= abs(row["bus_end"]) < .01 and abs(row["max_bus_recovery_V"]) < .01
                if fault in {"wire_A_open", "cap_A_short", "decoupler_A_short"}:
                    ok &= row["latchB"] > .99 and row["efpin_end"] < .8 and row["first_fuse_end"] < .01
                    ok &= row["min_B_vdd_after"] > 15 and row["upstream_inhibited_s"] > .20
                else:
                    ok &= row["latchA"] > .99 and row["enable_end"] < .4 and row["first_fuse_end"] > .99
        if not ok:
            raise ValueError(f"Unexpected circuit response: {job}")
    if expected:
        raise ValueError(f"Missing cases: {expected}")


def receipt(rows):
    return {
        "checkpoint": "CB-179",
        "hardware_verified": False,
        "scenario": "Loaded LT3086 at 27 C. The 0.1 ohm bus short starts at 180 ms. Observe to 549 ms.",
        "model": "Separate TPS3762 channels. A drives U4 ENABLE. B monitors the bus with its reference and supervisor powered upstream and pulls the first TPS26630 SHDN low.",
        "limits": "Each raw rail is fixed. eFuse and supervisor behavior are modeled. Model energy is integrated U4 terminal power, not transient junction temperature or SOA.",
        "sources": ["https://www.ti.com/lit/ds/symlink/tps2663.pdf", "https://www.ti.com/lit/ds/symlink/tps3762.pdf", "https://www.analog.com/media/en/technical-documentation/data-sheets/3086fb.pdf"],
        "model_sha256": {"LT3086.sub": MODEL_HASHES["LT3086.sub"], "TL431": TI_SHA, "BAV199": DIODE_SHA},
        "runs": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path, help="Check an existing CB-179 receipt")
    parser.add_argument("--executable", default="/Applications/LTspice.app/Contents/MacOS/LTspice")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    models = {VENDOR / "LT3086.sub": MODEL_HASHES["LT3086.sub"], TI_MODEL: TI_SHA, DIODE: DIODE_SHA}
    for path, digest in models.items():
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Model changed: {path}")
    if args.verify:
        verify(json.loads(args.verify.read_text())["runs"])
        print("Verified all 20 decks and fault responses.")
        raise SystemExit(0)
    jobs = [(rail, *case) for case in CASES for rail in (16.25, HIGH)]
    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(lambda job: simulate(job, args.executable), jobs))
    verify(rows)
    args.output.write_text(json.dumps(receipt(rows), indent=2) + "\n")
