"""Simulate delayed and repeated output shorts on the dual-reference U4 shutdown circuit."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from check_u4_foldback import MODEL_HASHES, POWER, VENDOR, solve_deck
from check_u4_uv_latch import HIGH, TI_MODEL, TI_SHA
from check_u4_uv_latch import make_deck as undervoltage_deck

DIODE = Path.home() / ".cache/renegade/diodes/BAV199.spice.txt"
COMMON_CASES = (
    (25, 0, 1, "fast", "none"),
    (40, 0, 1, "fast", "none"),
    (40, 12, 3, "fast", "none"),
    (40, 25, 3, "fast", "none"),
    (25, 6, 4, "slow", "none"),
    (8, 1, 18, "slow", "none"),
    (175, 0, 1, "slow", "reference_stuck_on"),
    (175, 0, 1, "slow", "memory_shorted"),
)
PROBES = {
    "u4_before_V": "MIN V(inp) FROM=.150 TO=.179",
    "u5_before_V": "MIN V(u5in) FROM=.150 TO=.179",
    "bus_before_V": "MIN V(bus) FROM=.150 TO=.179",
    "cts_before": "MAX V(cts2) FROM=.150 TO=.179",
    "latched_before": "MAX V(mlat) FROM=0 TO=.179",
    "latch_end": "FIND V(mlat) AT=.549",
    "latched_time_s": "INTEG if(V(mlat)>.5,1,0) FROM=.180 TO=.549",
    "cts_after": "MAX V(cts2) FROM=.180 TO=.549",
    "bus_end": "FIND V(bus) AT=.549",
    "energy_J": f"INTEG {POWER} FROM=.180 TO=.549",
}


def common_deck(raw, on, off, count, timer, fault, library, reference, diode):
    base, _ = undervoltage_deck((raw, 0.1, 0.225, 11.4), "ti", library, reference)
    lines = [line for line in base.splitlines() if not line.startswith(".meas ") and line != ".end"]
    deck = "\n".join(lines) + "\n"
    network = f'''RA2 bus ref2 31284
RB2 ref2 0 10100
XREF2 kat2 0 ref2 TL431
RK2 head kat2 10000
Ckat2 kat2 0 100p
Dm1 kat m DI_BAV199 temp=27
Dm2 kat2 m DI_BAV199 temp=27
Cmem m 0 47n
Rmema m sense 300k
Rmemb sense 0 82k
.lib "{diode}"'''
    if fault == "reference_stuck_on":
        network += "\nRfail kat 0 1"
    elif fault == "memory_shorted":
        network += "\nRmcsf m 0 1m"
    points = ["0 0"]
    for i in range(count):
        start = 0.180 + i * (on + off) / 1000
        stop = start + on / 1000
        assert stop + 0.00001 < 0.549
        points.extend(
            [f"{start:.7f} 0", f"{start + 0.00001:.7f} 1", f"{stop:.7f} 1", f"{stop + 0.00001:.7f} 0"]
        )
    edits = {
        "RS1 kat sense 76800\nRS2 sense 0 24900": network,
        ".tran 0 .37 0 10u": ".tran 0 .55 0 10u",
        ".temp 25": ".temp 27",
        next(x for x in lines if x.startswith("Vfault ctl 0")): "Vfault ctl 0 PWL("
        + " ".join(points)
        + ")",
    }
    if timer == "fast":
        edits.update(
            {
                "Ccts cts2 0 2.31e-08": "Ccts cts2 0 2.09e-08",
                "rcts=4.8e+06 tnc=0.0001": "rcts=3.2e+06 tnc=8.5e-05",
            }
        )
    for before, after in edits.items():
        assert deck.count(before) == 1, before
        deck = deck.replace(before, after)
    return (
        deck
        + ".save V(cts2) V(mov)\n"
        + "".join(f".meas tran {name} {expr}\n" for name, expr in PROBES.items())
        + ".end\n"
    )


def split_deck(job, library, reference, diode):
    raw, on, off, count, timer, fault = job
    deck = common_deck(raw, on, off, count, timer, "none", library, reference, diode)
    controls = {
        "Dm2 kat2 m DI_BAV199 temp=27": "Dm2 kat2 mb DI_BAV199 temp=27\nCmemB mb 0 47n\nRtopB mb senseB 300k\nRbottomB senseB 0 82k",
        "Rvdd head vdd2 0.001": "Rvdd head vdd2 4700\nRvddB head vddB 4700\nCvddB vddB 0 100n\nRclearB clearB 0 10k",
    }
    timer_cap = next(line for line in deck.splitlines() if line.startswith("Ccts cts2"))
    controls[timer_cap] = timer_cap + "\n" + timer_cap.replace("Ccts cts2", "CctsB ctsB")
    supervisor = next(line for line in deck.splitlines() if line.startswith("XSUP2 "))
    alternate = (
        "XSUPB vddB senseB 0 enable clearB ctsB uvB ovB latchB asB " + supervisor.split(" mas ", 1)[1]
    )
    controls[supervisor] = supervisor + "\n" + alternate
    for old, new in controls.items():
        assert deck.count(old) == 1, old
        deck = deck.replace(old, new)
    injected = {
        "none": "",
        "shutdown_wire_open": "Rfloat isolated_drains 0 100Meg",
        "cap_A_short": "Rfail m 0 1m",
        "cap_B_short": "Rfail mb 0 1m",
        "lower_A_short": "Rfail sense 0 1m",
        "stuck_A": "Rfail kat 0 1",
        "decoupler_A_short": "Rfail vdd2 0 1m",
    }
    if fault == "decoupler_A_short":
        # No credit for the failed channel holding shutdown low below power-on reset.
        old = supervisor + "\n"
        assert deck.count(old) == 1
        deck = deck.replace(old, supervisor.replace("porlow=1", "porlow=0") + "\n")
    if fault == "shutdown_wire_open":
        # Both open-drain pins can assert while their common track to U4 has fractured.
        for instance in ("XSUP2", "XSUPB"):
            line = next(line for line in deck.splitlines() if line.startswith(instance + " "))
            assert " 0 enable " in line
            deck = deck.replace(line, line.replace(" 0 enable ", " 0 isolated_drains "))
    deck = deck[: deck.index(".meas tran")] + injected[fault] + "\n"
    probes = {k: v for k, v in PROBES.items() if k not in ("latch_end", "latched_time_s")}
    probes.update(
        latchA="FIND V(mlat) AT=.549",
        latchB="FIND V(latchB) AT=.549",
        latchB_before="MAX V(latchB) FROM=0 TO=.179",
        ctsB_before="MAX V(ctsB) FROM=.150 TO=.179",
        trip_duration_s="INTEG if(max(V(latchB),V(mlat))>.5,1,0) FROM=.180 TO=.549",
        enable_end="FIND V(enable) AT=.549",
        vddB_pre="MIN V(vddB) FROM=.150 TO=.179",
    )
    deck += (
        ".save V(latchB) V(ctsB) V(vddB)\n"
        + "".join(f".meas tran {k} {v}\n" for k, v in probes.items())
        + ".end\n"
    )
    return deck, probes


SPLIT_CASES = (
    (25, 0, 1, "fast", "none"),
    (40, 0, 1, "fast", "none"),
    (175, 0, 1, "slow", "cap_A_short"),
    (175, 0, 1, "slow", "cap_B_short"),
    (175, 0, 1, "slow", "lower_A_short"),
    (175, 0, 1, "slow", "stuck_A"),
    (175, 0, 1, "slow", "decoupler_A_short"),
    (25, 6, 4, "slow", "cap_A_short"),
    (8, 1, 18, "slow", "cap_B_short"),
    (175, 0, 1, "slow", "shutdown_wire_open"),
)


def simulate(job, args):
    raw, on, off, count, timer, fault = job
    if args.topology == "split":
        deck, probes = split_deck(job, args.library, args.reference, args.diode)
    else:
        deck = common_deck(*job, args.library, args.reference, args.diode)
        probes = PROBES
    row = {
        "raw_V": raw,
        "on_ms": on,
        "off_ms": off,
        "count": count,
        "timer": timer,
        "fault": fault,
        "onset_s": 0.180,
        "short_ohm": 0.1,
        "deck_sha256": sha256(deck.encode()).hexdigest(),
    }
    return solve_deck(deck, probes, args.executable, row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=VENDOR)
    parser.add_argument("--reference", type=Path, default=TI_MODEL)
    parser.add_argument("--diode", type=Path, default=DIODE)
    parser.add_argument("--executable", default="/Applications/LTspice.app/Contents/MacOS/LTspice")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--topology", choices=("common", "split"), required=True)
    args = parser.parse_args()
    assert sha256((args.library / "LT3086.sub").read_bytes()).hexdigest() == MODEL_HASHES["LT3086.sub"]
    assert sha256(args.reference.read_bytes()).hexdigest() == TI_SHA
    assert (
        sha256(args.diode.read_bytes()).hexdigest()
        == "02fa139632be8876485863198d61fd3dddc077c9732c8d6565dd425709165ff8"
    )

    cases = SPLIT_CASES if args.topology == "split" else COMMON_CASES
    jobs = [(rail, *case) for rail in (16.25, HIGH) for case in cases]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda job: simulate(job, args), jobs))
    if not all(row["completed"] for row in results):
        raise RuntimeError([row for row in results if not row["completed"]])
    args.output.write_text(json.dumps(results, indent=2) + "\n")
