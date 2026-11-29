"""Test the C928/C929 mica candidates in the CB-077 reserve bank using LTspice."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
from multiprocessing import get_context
import json
from pathlib import Path
import re
import subprocess
from unittest.mock import patch
from functools import wraps

from check_mixer_capacitors import MODULE, cases, component, fault_case, pa
import charge_ready
from quiet_solver_agreement import capture, compare


def make_deck(row, models):
    fault = (row["shorted"], "quiet", row["source_sign"], None, 30, row["coupling"], 1)
    spec = (
        *models,
        "charged",
        row["forced_temp_C"],
        row["actual_terminal_pF"],
        row["bleed_kohm"],
        fault,
    )
    deck = capture(spec, row)
    for name, value in (
        ("CLOCAL8", row["actual_local_pF"]),
        ("Cterminal18", row["actual_terminal_pF"]),
    ):
        deck = component(deck, name, f"{value}p")
    return deck


def measure(task):
    row, net, bulk_r, ceramic_r, extra_nH, bulk_uF, step, ceramic_uF = task
    replacements = (
        ("Rbulk20", 0.018 + bulk_r),
        ("Rcer20", 0.00375 + ceramic_r),
        ("Lbulk20", f"{10 + extra_nH}n"),
        ("Cbulk20", f"{bulk_uF}u"),
        ("Ccer20", f"{ceramic_uF}u"),
    )
    for name, value in replacements:
        net = component(net, name, value)
    fields = dict(
        channel=row["shorted"],
        temp_C=row["forced_temp_C"],
        coupling=row["coupling"],
        source_sign=row["source_sign"],
        cap_sign=row["cap_corner_sign"],
        local_tol=row["local_tolerance"],
        actual_local_pF=row["actual_local_pF"],
        actual_terminal_pF=row["actual_terminal_pF"],
        added_bulk_ohm=bulk_r,
        added_ceramic_equivalent_ohm=ceramic_r,
        added_bulk_nH=extra_nH,
        bulk_uF=bulk_uF,
        ceramic_total_uF=ceramic_uF,
        shared_return_nH=float(re.search(r"^Lreturn20 \S+ \S+ ([.\d]+)n$", net, re.M)[1]),
        max_step_ns=step,
    )
    try:
        result = compare((net, row, step))
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        return dict(fields, completed=False, diagnostic=str(error)[-700:])
    return dict(
        fields, completed=True, quiet_peak_V=result["ltspice_V"], deck_sha256=result["deck_sha256"]
    )


def jobs(rows, models, group):
    for row in rows:
        if row["fixture"] != "charged":
            continue
        net = make_deck(row, models)
        hot_short = (
            row["forced_temp_C"] == 85
            and row["source_sign"] == -1
            and row["coupling"] == 0.25
            and row["cap_corner_sign"] == -1
        )
        if group == "controls" and hot_short:
            for step in (0.25, 0.1, 0.05):
                yield row, net, 0.15, 0.15, 0, 2640, step, 8
        if group == "corners":
            # Vary the two independently: the bulk part and the eight ceramic arms have separate tolerances.
            for bulk, ceramic in product((0.18, 0.22), repeat=2):
                yield row, net, bulk, ceramic, 0.5, 2640, 0.1, 8
        if group == "mounting" and hot_short:
            for bulk, ceramic, esl, capacity, step in product(
                (0.18, 0.22), (0.18, 0.22), (0.5, 5), (2640, 3960), (0.1, 0.05)
            ):
                yield row, net, bulk, ceramic, esl, capacity, step, 8
        if group == "ceramic" and hot_short:
            # Repeat the mounting sweep's largest-capacity/inductance combination
            # with the earlier ceramic upper bound and a 3 µF per arm sensitivity.
            for bulk, ceramic, ceramic_uF, step in product(
                (0.18, 0.22), (0.18, 0.22), (8, 21.12, 24), (0.1, 0.05)
            ):
                yield row, net, bulk, ceramic, 5, 3960, step, ceramic_uF
        if group == "return" and hot_short and row["local_tolerance"] == 0.05 and row["shorted"] == "B":
            # Vary the shared mixer return independently of the bulk capacitor branch.
            for shared_nH, resistance, step in product((3, 4, 5, 6), (0.18, 0.22), (0.1, 0.05)):
                changed = component(net, "Lreturn20", f"{shared_nH}n")
                yield row, changed, resistance, resistance, 0.5, 2640, step, 8
        if group == "coupling" and hot_short and row["local_tolerance"] == 0.05:
            # At elevated return inductance, determine whether separating the loops can recover margin.
            for shared_nH, k, resistance in product(
                (6, 8), (-0.125, -0.0625, 0, 0.0625, 0.125), (0.18, 0.22)
            ):
                changed = component(net, "Lreturn20", f"{shared_nH}n")
                changed = component(changed, "Kfault20", k)
                yield dict(row, coupling=k), changed, resistance, resistance, 0.5, 2640, 0.1, 8


def ngspice_jobs(models):
    for barriers, spec in cases(*models):
        if barriers != (20, 20):
            continue
        hot_quiet = (
            spec[2] == "charged" and spec[3] == 85 and spec[-1][2] == -1 and spec[-1][-2] == 0.25
        )
        for series_r in (0.15, 0.18, 0.22, 0.33):
            if hot_quiet:
                for step in (0.5, 0.25, 0.125):
                    yield spec, -1, step, series_r
            if spec[2] == "finite" and spec[-1] == (-1, 270):
                for sign in (-1, 1):
                    yield spec, sign, None, series_r


def ngspice_case(task):
    spec, sign, step, series_r = task
    if spec[2] == "charged":
        spec = (*spec[:-1], (*spec[-1][:-1], step))

    def with_resistance(func):
        @wraps(func)
        def run(*args, **kwargs):
            assert kwargs["storage_resistance"] == 0.15
            kwargs["storage_resistance"] = series_r
            return func(*args, **kwargs)

        return run

    with (
        patch.object(
            charge_ready.live_bias_short, "case", with_resistance(charge_ready.live_bias_short.case)
        ),
        patch.object(charge_ready, "trial", with_resistance(charge_ready.trial)),
    ):
        row = fault_case((spec, sign, 0.05))
    return dict(row, branch_added_R_ohm=series_r, requested_charged_step_ns=step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic", type=Path)
    parser.add_argument("us1g", type=Path)
    parser.add_argument(
        "--group",
        choices=("ngspice", "controls", "corners", "mounting", "ceramic", "return", "coupling"),
        required=True,
    )
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert sha256(args.sic.read_bytes()).hexdigest() == pa.pedal.MODEL_SHA
    assert sha256(args.us1g.read_bytes()).hexdigest() == pa.pedal.DIODE_SHA
    models = (str(args.sic), str(args.us1g))
    if args.group == "ngspice":
        tasks = list(ngspice_jobs(models))
        assert len(tasks) == 40
        with (
            get_context("spawn").Pool(args.workers, maxtasksperchild=2) as pool,
            args.output.open("w", buffering=1) as out,
        ):
            for result in pool.imap_unordered(ngspice_case, tasks, chunksize=1):
                out.write(json.dumps(result) + "\n")
        raise SystemExit(0)
    rows = json.loads((MODULE / "review/mixer-capacitor-trials.json").read_text())[
        "prescribed_source_faults"
    ]
    tasks = list(jobs(rows, (str(args.sic), str(args.us1g)), args.group))
    assert (
        len(tasks)
        == {
            "controls": 12,
            "corners": 256,
            "mounting": 128,
            "ceramic": 96,
            "return": 16,
            "coupling": 40,
        }[args.group]
    )
    with (
        ThreadPoolExecutor(max_workers=args.workers) as pool,
        args.output.open("w", buffering=1) as out,
    ):
        for result in pool.map(measure, tasks):
            out.write(json.dumps(result) + "\n")
