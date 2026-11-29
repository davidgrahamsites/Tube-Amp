"""Replay the 12 V regulator into an output fault that clears at 105 ms."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
RAW = {"low": 16.17763659047084, "high": 26.92019737485784}
VENDOR = Path.home() / "Library/Application Support/LTspice/lib/sub"
MODEL_HASHES = {
    "LT3086.sub": "b444060ec9908134400068ac6daf3354999bf33c656beba433411504ac214d61",
    "LTC5.lib": "2a10d3175552db4ae8ee95f3eb5e567e8d1ebc4c68407537dfc46039373a5184",
}
POWER = "(V(inp)*I(Vin)-V(out)*I(Vout)+V(set)*I(Rset)-V(ilim)*I(Vsense))"


def program(mode, library, mirror_uA):
    if mode == "original":
        return "Rlim mon 0 1800"
    # The reference uses a finite slope above the 2.50 V knee. The two power switches
    # in the template are behavioral. U4 and the trial LT6003 use the actual ADI models.
    circuit = """Rlim mon 0 2.43k
Radjust ctrl mon 6.98k
Rfeedref src fref 10k
Bshunt fref 0 I=max(0,(V(fref)-2.50)/.8)
Cref fref 0 100n
Rtop fref vplus 10k
Rbot vplus 0 30.1k
Rin_fb res minus 100k
Rf ctrl minus 18.7k"""
    driver = {
        "linear": f'Xfold vplus minus fref 0 ctrl LT6003\n.lib "{library}/LTC5.lib"',
        "failed_low": "Rfail ctrl 0 .1",
        "failed_high": "Rfail ctrl fref .1",
    }
    if mirror_uA:
        # Perturb the monitor current at load. Keep its effective output nonnegative.
        circuit += f"\nBmirror 0 mon I=max({mirror_uA}u,-max(0,I(Vsense)))"
    return circuit + "\n" + driver[mode]


def make_deck(case, library, diagnostic=False):
    bank, load, temp, mode, fault, profile, mirror, sustained_iq = case
    knee = 0.25 if profile == "constant" else 11.4
    close = 1e-6 if profile == "preexisting" else 0.05
    iq = (
        ".025"
        if sustained_iq
        else f"{0.02117 if bank.startswith('low') else 0.02353}*limit(V(res)/11.4,0,1)"
    )
    measures = dict(
        p_short=f"AVG {POWER} FROM=.09 TO=.103",
        v_short="AVG V(res) FROM=.09 TO=.103",
        i_short="AVG I(Vin) FROM=.09 TO=.103",
        v_start="FIND V(res) AT=.045",
        v_recover="FIND V(res) AT=.139",
        ef1="MAX V(s1lat)",
        ef2="MAX V(s2lat)",
    )
    if bank == "low_slow":
        measures.update(
            input_floor="MIN V(inp) FROM=.035 TO=.049", output_floor="MIN V(res) FROM=.035 TO=.049"
        )
    if diagnostic:
        # Vin also supplies Bgx, the explicit input-current allowance. Separate its power.
        extra_power = f"V(inp)*({iq})"
        measures.update(
            p_allowance=f"AVG ({extra_power}) FROM=.09 TO=.103",
            p_device=f"AVG ({POWER}-{extra_power}) FROM=.09 TO=.103",
        )
    saves = []
    if mode != "original":
        saves = [".save V(fref) V(ctrl)"]
        measures.update(v_ref="AVG V(fref) FROM=.09 TO=.103", v_ctrl="AVG V(ctrl) FROM=.09 TO=.103")
    commands = saves + [f".meas tran {name} {expression}" for name, expression in measures.items()]
    values = dict(
        BANK_V=RAW["low" if bank == "low_slow" else bank],
        FEED_R=8.066500339999997 if bank == "low_slow" else 7.533499660000001,
        CURRENT_PROGRAM=program(mode, library, mirror),
        LOAD_A=load,
        LOAD_KNEE=knee,
        EXTRA_GROUND=iq,
        CLOSE_S=close,
        FULL_S=close + 10e-6,
        FAULT_G=f"{1 / fault:.12g}",
        REG_MODEL=library / "LT3086.sub",
        TEMP=temp,
        MEASURE="\n".join(commands),
    )
    switch_parameters = {
        "UV_RISE": ("15.1", "15.9"),
        "UV_FALL": ("14.0", "15.1"),
        "SLEW": ("2.92172e+03", "1.72366e+03"),
        "LIMIT_A": ("0.6628702280876195", "0.5412647553115782"),
        "FAST_A": ("1.325740456175239", "1.0825295106231565"),
        "TIMER_A": ("0.6429841212449909", "0.5250268126522308"),
        "SWITCH_DESCRIPTION": ("ilim=0.6629 sr=2921.7", "ilim=0.5413 sr=1723.7"),
    }
    values.update({name: pair[int(bank == "low_slow")] for name, pair in switch_parameters.items()})
    deck = re.sub(r"@(\w+)@", lambda m: str(values[m[1]]), (HERE / "u4-foldback.cir").read_text())
    if diagnostic:
        deck = deck.replace("method=gear", "method=trap")
    return deck, measures


def measure(case, library, executable, diagnostic=False):
    deck, probes = make_deck(case, library, diagnostic)
    keys = (
        "bank",
        "load_A",
        "temp_C",
        "mode",
        "fault_ohm",
        "load_profile",
        "mirror_shift_uA",
        "fixed_25mA",
    )
    row = dict(zip(keys, case), deck_sha256=sha256(deck.encode()).hexdigest())
    return solve_deck(deck, probes, executable, row)


def solve_deck(deck, probes, executable, row):
    with TemporaryDirectory(prefix="renegade-u4-foldback-") as td:
        path = Path(td) / "u4.cir"
        path.write_text(deck)
        try:
            process = subprocess.run([executable, "-b", str(path)], capture_output=True, timeout=300)
        except subprocess.TimeoutExpired:
            return dict(row, completed=False, diagnostic="LTspice timeout")
        logfile = path.with_suffix(".log")
        log = (
            logfile.read_bytes().decode("utf-16le")
            if logfile.exists()
            else process.stdout.decode(errors="replace")
        )
        if process.returncode or re.search(
            "fatal error|timestep too small|simulation failed", log, re.I
        ):
            return dict(row, completed=False, diagnostic=log[-800:])
        for name in probes:
            m = re.search(rf"^{name}:.*?=\s*([-+.\deE]+)", log, re.M | re.I)
            if not m or not math.isfinite(float(m[1])):
                return dict(row, completed=False, diagnostic=f"Incomplete {name}")
            row[name] = float(m[1])
    return dict(row, completed=True)


def jobs(group):
    if group == "diagnostic":
        # Repeat both solver timeouts, the largest budgeted overload, and the nominal controls.
        yield "high", 0.352825, 25, "failed_low", 0.1, "preexisting", 0, False
        yield "high", 0.002603, 98, "linear", 0.1, "proportional", 60, True
        yield "high", 0.352825, 98, "linear", 47, "proportional", -60, True
        for resistance in (0.1, 22):
            yield "high", 0.002603, 25, "linear", resistance, "proportional", 0, False
    elif group == "lowline":
        for mode, temp, load in product(("original", "linear"), (25, 98), (0.352825, 0.3541)):
            yield "low_slow", load, temp, mode, 0.1, "proportional", 0, False
    elif group == "screen":
        for bank, load in (("low", 0.352825), ("high", 0.002603), ("high", 0.352825)):
            for temp, fault in product((25, 98), (0.1, 3.3, 10, 15, 22, 33, 47)):
                yield bank, load, temp, "linear", fault, "proportional", 0, False
        for mode, profile in product(
            ("failed_low", "failed_high", "linear"), ("constant", "preexisting", "proportional")
        ):
            yield "high", 0.352825, 25, mode, 0.1, profile, 0, False
        for bank, load in (("low", 0.352825), ("high", 0.002603)):
            yield bank, load, 25, "original", 0.1, "proportional", 0, False
    else:
        for load, fault, mirror, fixed in product(
            (0.002603, 0.352825), (0.1, 10, 15, 22, 27, 33, 47), (-60, 0, 60), (False, True)
        ):
            yield "high", load, 98, "linear", fault, "proportional", mirror, fixed


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--library", type=Path, default=VENDOR)
    p.add_argument("--executable", default="/Applications/LTspice.app/Contents/MacOS/LTspice")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--group", choices=("screen", "sensitivity", "lowline", "diagnostic"), required=True)
    args = p.parse_args()
    actual = {name: sha256((args.library / name).read_bytes()).hexdigest() for name in MODEL_HASHES}
    if actual != MODEL_HASHES:
        raise SystemExit("Vendor model hashes differ from the recorded fixture")
    tasks = list(dict.fromkeys(jobs(args.group)))
    with (
        ThreadPoolExecutor(max_workers=args.workers) as pool,
        args.output.open("w", buffering=1) as out,
    ):
        for row in pool.map(lambda x: measure(x, args.library, args.executable, args.group == "diagnostic"), tasks):
            out.write(json.dumps(row) + "\n")
