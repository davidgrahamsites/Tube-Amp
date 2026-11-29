"""Replay the proposed two-port mixer return in the charged-bank LTspice fixture."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from math import sqrt
from pathlib import Path
import re
import subprocess

from check_mica_bank import MODULE, compare, component, make_deck, pa


def geometry(net, fault_nH, coupling_sign, route="local"):
    # Claude's 35 MHz copper extraction. Values are rounded as in the ngspice trial.
    la, lb, mutual_ab = 0.6917, 1.9448, -0.1809
    ma, mb = 0.0099 * coupling_sign, -0.1081 * coupling_sign
    if route in ("remote", "remote_stress"):
        la, lb, mutual_ab = 24.1772, 18.2719, 18.4603
    if route == "remote_stress":
        # An imposed common external mutual inductance. The remote PCB has not been measured.
        ma = mb = 1.7 * coupling_sign
    kab = mutual_ab / sqrt(la * lb)
    kfa = ma / sqrt(fault_nH * la)
    kfb = mb / sqrt(fault_nH * lb)
    assert 1 + 2 * kab * kfa * kfb > kab**2 + kfa**2 + kfb**2
    for ref, tail, node, inductance in (
        ("RSH", "retour", "localA", la),
        ("RSHB20", "retourB20", "localB", lb),
    ):
        pattern = rf"^{ref} {tail} common20 (\S+)$"
        net, count = re.subn(
            pattern,
            rf"{ref} {tail} {node} \1\nL{node} {node} common20 {inductance}n",
            net,
            flags=re.M,
        )
        assert count == 1
    for name, value in (
        ("Lreturn20", ".001n"), ("Lfault20", f"{fault_nH}n"),
        ("Lneck20", ".25n"), ("Lcer20", ".70n"), ("Lbulk20", "27.13n"),
        ("Kfault20", "1e-9"),
    ):
        net = component(net, name, value)
    couplings = [f"Ktails LlocalA LlocalB {kab:.10g}"]
    if coupling_sign:
        couplings.extend((f"Kfa Lfault20 LlocalA {kfa:.10g}", f"Kfb Lfault20 LlocalB {kfb:.10g}"))
    body, terminator, tail = net.rpartition(".end")
    assert terminator and not tail.strip()
    return body + "\n".join(couplings) + "\n.end\n"


def jobs(rows, models, suite):
    for row in rows:
        if row["fixture"] != "charged" or row["coupling"] != 0.25:
            continue
        base = make_deck(row, models)
        if suite == "routing":
            if not (row["shorted"] == "B" and row["forced_temp_C"] == 85 and
                    row["source_sign"] == row["cap_corner_sign"] == -1 and row["local_tolerance"] == 0.05):
                continue
            cases = [(3.79, sign, 0.20, 0.05) for sign in (-1, 0, 1)]
        elif suite == "resolution":
            point = (row["shorted"], row["forced_temp_C"], row["source_sign"], row["cap_corner_sign"])
            # The two hot ngspice interruptions and the one cold LTspice interruption.
            if row["local_tolerance"] != 0.05 or point not in {
                ("A", 85, 1, -1), ("B", 85, 1, 1), ("A", -25, -1, 1)
            }:
                continue
            cases = [(2.0, 0, 0.18, t) for t in (0.1, 0.05, 0.025)]
        elif suite == "replay":
            cases = [(2.0, 0, r, 0.1) for r in (0.18, 0.20, 0.22)]
        elif row["source_sign"] == -1 and row["cap_corner_sign"] == -1 and row["local_tolerance"] == 0.05:
            cases = product((2.0, 3.79, 5.17, 13.58), (-1, 1), (0.18, 0.22), (0.05,))
        else:
            continue
        for fault, sign, resistance, step in cases:
            for route in (("local", "remote", "remote_stress") if suite == "routing" else ("local",)):
                net = geometry(base, fault, sign, route)
                assert net.count("Ktails LlocalA LlocalB") == 1
                net = component(net, "Rbulk20", 0.018 + resistance)
                net = component(net, "Rcer20", 0.00375 + resistance)
                if suite == "routing":
                    net = net.replace("\n.end\n", f"\n* return route {route}\n.end\n")
                yield net, row, fault, sign, resistance, step
                if suite == "resolution":
                    old = ".options method=gear maxord=2"
                    assert net.count(old) == 1
                    yield net.replace(old, ".options method=trap maxord=2"), row, fault, sign, resistance, step


def run(case, timeout_s=120, extend_endpoint=False):
    net, row, fault, sign, resistance, step = case
    fields = dict(channel=row["shorted"], temp_C=row["forced_temp_C"], source_sign=row["source_sign"],
                  cap_sign=row["cap_corner_sign"], grade=row["local_tolerance"], fault_nH=fault,
                  coupling_sign=sign, added_ohm=resistance, step_ns=step,
                  method=re.search(r"^\.options method=(\w+)", net, re.M)[1])
    route = re.search(r"^\* return route (\w+)$", net, re.M)
    if route:
        fields["return_route"] = route[1]
    if extend_endpoint:
        fields.update(endpoint_us=15.01, scoring_end_us=15)
    try:
        answer = compare((net, row, step), timeout_s=timeout_s, extend_endpoint=extend_endpoint)
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        return dict(fields, completed=False, diagnostic=str(error)[-600:])
    return dict(fields, completed=True, peak_V=answer["ltspice_V"], deck_sha256=answer["deck_sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic", type=Path)
    parser.add_argument("diode", type=Path)
    parser.add_argument("--suite", choices=("replay", "sites", "resolution", "routing"), required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120, help="Maximum seconds for one LTspice solve")
    parser.add_argument("--extend-endpoint", action="store_true",
                        help="Run to 15.01 µs and retain the 0–15 µs measurement window")
    args = parser.parse_args()
    for path, digest in ((args.sic, pa.pedal.MODEL_SHA), (args.diode, pa.pedal.DIODE_SHA)):
        assert sha256(path.read_bytes()).hexdigest() == digest
    rows = json.loads((MODULE / "review/mixer-capacitor-trials.json").read_text())["prescribed_source_faults"]
    cases = list(jobs(rows, (str(args.sic), str(args.diode)), args.suite))
    assert len(cases) == {"replay": 96, "sites": 64, "resolution": 18, "routing": 9}[args.suite]
    with ThreadPoolExecutor(max_workers=args.workers) as pool, args.output.open("w", buffering=1) as out:
        for result in pool.map(lambda case: run(case, args.timeout, args.extend_endpoint), cases):
            print(json.dumps(result), file=out)
