"""Examine U5 discharge-path faults with a source-only regulator and a reverse-junction proxy."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from check_u4_foldback import solve_deck

MODEL_SHA = "47cf460387bd0de77ba22f0bcc316feda827427c35bc142a570e981dcefca4ee"
LT = "/Applications/LTspice.app/Contents/MacOS/LTspice"
CASES = [(1, "intact"), (1, "D209_short"), (2, "D209_short"), (2, "second_short"),
         (2, "both_short"), (1, "U5_pass_short"), (1, "D206_short"),
         (0, "input_short"), (1, "input_short"), (2, "input_short")]


def simulate(model, args):
    count, fault, bus, load = args
    parts = []
    if count:
        node = "middle" if count == 2 else "return_pin"
        parts.extend(("Ltrace1 out forward 2n", f"D209 forward {node} DI_B340LA",
                      "Ltrace2 return_pin inp 2n"))
        if count == 2:
            parts.append("Dsecond middle return_pin DI_B340LA")
        if fault in ("D209_short", "both_short"):
            parts.append(f"Sdiode1 forward {node} trip 0 SHORT")
        if fault in ("second_short", "both_short"):
            parts.append("Sdiode2 middle return_pin trip 0 SHORT")
    terminals = {"input_short": "inp 0", "U5_pass_short": "inp out", "D206_short": "bus out"}
    if fault in terminals:
        parts.append(f"Sfailed {terminals[fault]} trip 0 SHORT")
    deck = f"""U5 reverse path and stuck-on fault, 27 degrees C.
Vbus bus 0 PWL(0 0 5m {bus})
R803 bus mid 10
R804 mid inp 9.1
C205 inp 0 330n
Bpass inp out I=limit(20*(5-V(out)),0,1.5)*limit((V(inp)-V(out)-0.5)/1.5,0,1)
Biq inp 0 I=5m*limit(V(inp)/3,0,1)
Dinternal out inp DREV
.model DREV D(IS=1p N=1.2 RS=1)
D206 out bus D4007
.model D4007 D(IS=76.9p RS=42m BV=1000 CJO=26.5p N=1.45 TT=4.32u)
C206 local_c 0 100n
R206 out local_c 0.03
Rfeed out a 0.07
Lfeed a b 60n
Resr b c 0.6
C207 c d 47u
Lreturn d e 60n
Rreturn e 0 0.07
R215 out 0 820
Bload out 0 I={load}*limit(V(out)/2.5,0,1)
Vtrip trip 0 PWL(0 0 10m 0 10.001m 1)
.model SHORT SW(Ron=0.01 Roff=1e12 Vt=0.5 Vh=0.01)
"""
    deck += "\n".join(parts) + "\n" + model + "\n"
    probes = dict(pre="FIND V(out) AT=9.9m", final="FIND V(out) AT=29m",
                  peak="MAX V(out) FROM=10m TO=30m", reverse_V="MAX V(out,inp) FROM=10m TO=30m",
                  junction_A="MAX I(Dinternal) FROM=10m TO=30m",
                  junction_J="INTEG max(V(out,inp)*I(Dinternal),0) FROM=10m TO=30m")
    deck += ".options plotwinsize=0\n.temp 27\n.tran 0 30m 0 0.2u\n"
    deck += "".join(f".meas tran {name} {value}\n" for name, value in probes.items()) + ".end\n"
    row = dict(series_devices=count, fault=fault, bus_V=bus, load_A=load, deck_sha256=sha256(deck.encode()).hexdigest())
    result = solve_deck(deck, probes, LT, row)
    if not result.get("completed") or not 4.98 < result["pre"] < 5.01:
        raise ValueError(result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.model.read_bytes()
    assert sha256(raw).hexdigest() == MODEL_SHA
    model = ".MODEL DI_B340LA " + raw.decode().split(".MODEL DI_B340LA ",1)[1].strip()
    jobs = [(n, f, v, i) for (n, f), v, i in product(CASES, (11.4, 13.2), (0.01, 0.15))]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda job: simulate(model, job), jobs))
    result = dict(temperature_C=27, B340LA_model_sha256=MODEL_SHA, source="https://www.diodes.com/datasheet/download/B340LA.pdf",
                  circuit="10 and 9.1 ohm feed; D206 to bus; 820 ohm output bleed; 100 nF and 47 uF. Assumed 0.07 ohm/60 nH per bulk lead, 0.6 ohm capacitor ESR. Stiff bus and 10 milliohm short applied at 10 ms.",
                  limits="Behavioral U5 cannot establish reverse-junction survival or high-frequency stability. The bus-short load excludes destructive logic conduction. Absolute logic supply limit 7 V; recommended maximum 6 V.",
                  cases=rows)
    args.output.write_text(json.dumps(result,indent=2)+"\n")
