"""Replay the hot charged B short with progressively smaller maximum time steps."""

import argparse
from itertools import product
import json
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from check_mixer_capacitors import MODULE, cases, fault_case, gain

EXTRA_OPTIONS = ".options reltol=1e-4 trtol=3 chgtol=1e-16"


def simulate(args):
    spec, tolerance, step_ns, options = args
    spec = (*spec[:-1], (*spec[-1][:-1], step_ns))
    original_load = gain._load

    def configure(deck):
        if options:
            assert deck.rstrip().endswith(".end")
            deck = deck.rstrip()[:-4] + options + "\n.end"
        original_load(deck)

    with patch.object(gain, "_load", configure):
        row = fault_case((spec, -1, tolerance))
    return dict(row, added_solver=options, requested_step_ns=step_ns)


def check(rows):
    expected = set(product((0.01, 0.05), (1, 0.5, 0.25), ("", EXTRA_OPTIONS)))
    assert {(r["local_tolerance"], r["requested_step_ns"], r["added_solver"]) for r in rows} == expected
    assert len(rows) == len(expected)
    successful = [r for r in rows if r["completed"]]
    points = [r for r in successful if not r["added_solver"]]
    assert len(points) == 6 and all(abs(r["stop_us"] - 15) < 1e-6 for r in points)
    for tol in (0.01, 0.05):
        values = {
            r["requested_step_ns"]: r["quiet_peak_V"] for r in points if r["local_tolerance"] == tol
        }
        assert values[1] < 0.7 < values[0.25]
    return dict(
        checkpoint="CB-166",
        test="Hot B charged short, quiet receiver, positive mutual coupling",
        quiet_limit_V=0.7,
        completed=len(successful),
        requested=len(rows),
        measured_failures=[
            dict(
                tolerance=r["local_tolerance"], step_ns=r["requested_step_ns"], peak_V=r["quiet_peak_V"]
            )
            for r in successful
            if r["quiet_peak_V"] > 0.7
        ],
        boundary="The maximum time step changes the decision. A converged hardware prediction has not been established.",
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic")
    parser.add_argument("us1g")
    parser.add_argument("--output", type=Path, default=MODULE / "review/mute-fault-resolution.json")
    args = parser.parse_args()
    (spec,) = [
        s
        for barriers, s in cases(args.sic, args.us1g)
        if barriers == (20, 20)
        and s[2] == "charged"
        and s[3] == 85
        and s[-1][:3] == ("B", "quiet", -1)
        and s[-1][-2] == 0.25
    ]
    with get_context("spawn").Pool(2, maxtasksperchild=1) as pool:
        rows = pool.map(
            simulate, product([spec], (0.01, 0.05), (1, 0.5, 0.25), ("", EXTRA_OPTIONS)), chunksize=1
        )
    args.output.write_text(json.dumps(check(rows), indent=1) + "\n")
