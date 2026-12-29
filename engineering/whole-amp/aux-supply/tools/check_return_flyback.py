"""CB-409. Run one isolated gate supply through startup and loss of its active load."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json
from math import sqrt
from pathlib import Path
from tempfile import gettempdir

from u4_current_limit import MODULE, measures

MODEL = Path.home() / "Library/Application Support/LTspice/lib/sub/LT8300.sub"
WINDING = "https://www.we-online.com/components/products/datasheet/750312559.pdf"
CONTROLLER = (
    "https://www.analog.com/media/en/technical-documentation/data-sheets/lt8300.pdf"
)


def diode_card(part):
    if part == "generic":
        return ".model rect D(Is=2u N=1.22 Rs=.3 Cjo=80p Vj=.5 M=.45 BV=100 IBV=.1m)"
    library = Path.home() / "Library/Application Support/LTspice/lib/cmp/standard.dio"
    data = library.read_bytes()
    source = data.decode("utf-16" if data.startswith(b"\xff\xfe") else "latin1")
    prefix = ".model RB168MM150 "
    (card,) = [line for line in source.splitlines() if line.startswith(prefix)]
    return ".model rect " + card[len(prefix) :]


def run_case(args, *, part):
    source, ambient, step_ns = args
    copper = 1.0 + 0.00393 * (ambient - 20.0)
    deck = f"""Independent LT8300 1:1 gate rail with active load removal
.lib "{MODEL}"
.temp {ambient}
Vraw src 0 PWL(0 0 100u 0 300u {source})
Rlead src vin .1
Cin vin 0 4.7u Rser=.05
Xfly vin 0 fb sw vin LT8300
Rfb sw fb 185k
Lpri vin sw 300u Rser={1.1 * copper}
Lsec 0 an 300u Rser={0.875 * copper}
Kfly Lpri Lsec {sqrt(1.0 - 4.0 / 300.0):.12f}
Rsn sw sn 220
Csn sn vin 100p
Dfly an out rect
{diode_card(part)}
Cout out 0 4.7u Rser=.08
Rpre out 0 33k
Vctl ctl 0 PWL(0 1 9m 1 9.001m 0 11m 0 11.001m 1)
Bload out 0 I=2.5m*V(ctl)*limit(V(out),0,1)
.tran 0 14m 0 {step_ns}n
.save V(out) V(src) I(Vraw) V(sw) V(an)
"""
    tests = {
        "loaded_min_V": "MIN V(out) FROM=7m TO=9m",
        "loaded_max_V": "MAX V(out) FROM=7m TO=9m",
        "removed_peak_V": "MAX V(out) FROM=9m TO=11m",
        "whole_peak_V": "MAX V(out)",
        "raw_W": "AVG -V(src)*I(Vraw) FROM=7m TO=9m",
        "switch_peak_V": "MAX V(sw)",
        "diode_reverse_V": "MAX V(out,an)",
        "restored_min_V": "MIN V(out) FROM=13m TO=14m",
        "start_V": "FIND V(out) AT=7m",
        "end_V": "FIND V(out) AT=9m",
    }
    deck += "".join(f".meas TRAN {key} {expr}\n" for key, expr in tests.items())
    fingerprint = sha256(deck.encode() + MODEL.read_bytes()).hexdigest()
    cache = Path(gettempdir()) / "renegade-cb409"
    cache.mkdir(exist_ok=True)
    cached = cache / (fingerprint + ".json")
    if cached.exists():
        return json.loads(cached.read_text())
    values = measures(deck, [key.lower() for key in tests], timeout=180)
    row = dict(
        raw_V=source,
        ambient_C=ambient,
        step_ns=step_ns,
        measurements={key: values[key.lower()] for key in tests},
        deck_sha256=sha256(deck.encode()).hexdigest(),
    )
    cached.write_text(json.dumps(row, allow_nan=False))
    return row


def compare_pair(coarse, fine, vlo, vhi, rating):
    a, b = coarse["measurements"], fine["measurements"]
    residual = {key: abs(a[key] - b[key]) for key in b}
    values = {
        "loaded_in_receiver_range": all(
            m["loaded_min_V"] >= vlo
            and m["loaded_max_V"] <= vhi
            and m["restored_min_V"] >= vlo
            for m in (a, b)
        ),
        "load_removal_in_receiver_range": max(a["removed_peak_V"], b["removed_peak_V"])
        <= vhi,
        "absolute_gate_voltage": max(a["whole_peak_V"], b["whole_peak_V"]) < 20.0,
        "input_power": max(a["raw_W"], b["raw_W"]) <= 0.120,
        "switch_voltage": max(a["switch_peak_V"], b["switch_peak_V"]) < 150.0,
        "rectifier_reverse": max(a["diode_reverse_V"], b["diode_reverse_V"]) < rating,
        "settled_window": max(abs(m["end_V"] - m["start_V"]) for m in (a, b)) < 0.060,
        "step_agreement": residual["raw_W"] < 0.002
        and residual["removed_peak_V"] < 0.050
        and residual["whole_peak_V"] < 0.050,
    }
    return values, residual


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--rohm",
        action="store_true",
        help="compare the 150 V RB168MM150 with the original generic diode",
    )
    args = cli.parse_args()
    part = "RB168MM150" if args.rohm else "generic"
    rating = 150.0 if args.rohm else 100.0
    prior = MODULE / "results/return-gate-bias.json"
    reference = json.loads(prior.read_text())
    vlo, vhi = reference["trials"][1]["output_range_V"]
    jobs = list(product((16.0, 17.5, 30.0), (25, 70), (100, 50)))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = []
        for row in pool.map(partial(run_case, part=part), jobs):
            rows.append(row)
            print(f"{len(rows)} of {len(jobs)} traces", flush=True)
    checks = []
    for coarse, fine in zip(rows[::2], rows[1::2], strict=True):
        values, residual = compare_pair(coarse, fine, vlo, vhi, rating)
        checks.append(
            dict(
                raw_V=fine["raw_V"],
                ambient_C=fine["ambient_C"],
                criteria=values,
                time_step_differences=residual,
                passed=all(values.values()),
            )
        )
    refinements = []
    if args.rohm:
        # Keep the 100/50 ns result in the receipt. Compare two finer runs
        # with the same limits when the original pair disagrees on a peak.
        for comparison in checks:
            if comparison["criteria"]["step_agreement"]:
                continue
            case = (comparison["raw_V"], comparison["ambient_C"])
            with ThreadPoolExecutor(max_workers=2) as pool:
                pair = list(
                    pool.map(partial(run_case, part=part), [(*case, 25), (*case, 12.5)])
                )
            criteria, delta = compare_pair(*pair, vlo, vhi, rating)
            for key, passed in comparison["criteria"].items():
                if key != "step_agreement":
                    criteria[key] &= passed
            comparison["initial_passed"] = comparison["passed"]
            comparison["refined_criteria"] = criteria
            comparison["passed"] = all(criteria.values())
            refinements.append(dict(rows=pair, differences=delta))
    out = dict(
        checkpoint="CB-410" if args.rohm else "CB-409",
        hardware_verified=False,
        rectifier=part,
        rectifier_rated_V=rating,
        rectifier_model_sha256=sha256(diode_card(part).encode()).hexdigest(),
        source_sha256={
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in (MODEL, prior, Path(__file__))
        },
        sources=[CONTROLLER, WINDING]
        + (
            [
                "https://www.rohm.com/products/diodes/schottky-barrier-diodes/ultra-low-ir/rb168mm150-product"
            ]
            if args.rohm
            else []
        ),
        receiver_range_V=[vlo, vhi],
        rows=rows,
        checks=checks,
        refinements=refinements,
        assumptions="One magnitude-referenced converter with a stiff source; no common-mode or coupling between supplies. Nominal 300 uH and 1:1 turns, 4 uH primary shorted-secondary leakage, linear magnetics, 20 C DCR with copper temperature coefficient. The selected diode card is identified above. The 220 ohms/100 pF snubber, lead and capacitor ESR are trial values. Core loss and bias, capacitance spread, actual rectifier and JFET gate dynamics require evidence.",
    )
    filename = "return-flyback-rohm.json" if args.rohm else "return-flyback.json"
    (MODULE / "results" / filename).write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )
    for x in checks:
        print(
            x["raw_V"],
            x["ambient_C"],
            [k for k, v in x.get("refined_criteria", x["criteria"]).items() if not v],
        )


if __name__ == "__main__":
    main()
