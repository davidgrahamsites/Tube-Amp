"""Repeat the receiver reference cases with the chosen C928 mica grade."""

import argparse
from hashlib import sha256
import json
from multiprocessing import get_context
from pathlib import Path

from check_mixer_capacitors import RECEIVER, pa, replay


def inputs(kind):
    if kind == "tone":
        rows = json.loads((RECEIVER / "results/centered-tones.json").read_text())["rows"]
    else:
        data = json.loads((RECEIVER / "results/centered-gain.json").read_text())
        rows = [row for group in ("corners", "interior", "peak") for row in data[group]]
    return {kind + ":" + sha256(json.dumps(r, sort_keys=True).encode()).hexdigest(): r for r in rows}


def run(task):
    key, case = task
    return key, replay(case)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic", type=Path)
    parser.add_argument("diode", type=Path)
    parser.add_argument("--kind", required=True, choices=("band", "tone"))
    parser.add_argument("--grade", required=True, type=float, choices=(0.01, 0.05))
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    models = [str(options.sic), str(options.diode)]
    for path, digest in ((options.sic, pa.pedal.MODEL_SHA), (options.diode, pa.pedal.DIODE_SHA)):
        assert sha256(path.read_bytes()).hexdigest() == digest
    reference = inputs(options.kind)
    done = set()
    if options.output.exists():
        for line in options.output.read_text().splitlines():
            key, row = json.loads(line)
            if key in done or key not in reference or row["local_tolerance"] != options.grade:
                raise ValueError("Output belongs to a different sweep or contains a duplicate key")
            done.add(key)
    cases = ((k, (models, r, options.grade, options.kind)) for k, r in reference.items() if k not in done)
    with get_context("spawn").Pool(options.workers, maxtasksperchild=16) as pool, options.output.open("a", buffering=1) as out:
        for result in pool.imap_unordered(run, cases):
            print(json.dumps(result), file=out)
