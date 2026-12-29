"""Report changed pad centers and compare the film manufacturer’s spacing guidance."""
from collections import defaultdict
import csv
import io
import json
import math
import re
import sexpdata as sx
from fit_native import one
import sys
from shapely.geometry import box

from mechanical import OUT, SRC, BOARD, LOCK, TARGET, EVIDENCE, IDENTITY, BASE, adapter, model, read, sha, tidy

PADS = EVIDENCE / "pads.csv"
CHECK = EVIDENCE / "spacing.json"


def changed(board, refs):
    data = defaultdict(list)
    for p in board.pads():
        if p.ref in refs:
            data[p.ref].append((p.number or "slot", p.net or "", p.x, p.y))
    return {k: sorted(v) for k, v in data.items()}


def centers(records, before, after):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["Reference", "Pin", "Net", "Old X mm", "Old Y mm", "New X mm",
                     "New Y mm", "Change X mm", "Change Y mm", "Old angle deg", "New angle deg"])
    totals, slots = 0, 0
    for ref in sorted(records):
        for old, new in zip(before[ref], after[ref], strict=True):
            pin, net, x, y = old
            assert old[:2] == new[:2]
            u, v = new[2:]
            assert math.hypot(x-u, y-v) > 0
            a, b = records[ref]
            writer.writerow([ref, pin, net, *[f"{k:.6f}" for k in (x, y, u, v, u-x, v-y)], a[2], b[2]])
            if pin == "slot":
                slots += 1
            else:
                totals += 1
    assert slots == 1
    return out.getvalue(), totals


def bodies(path, description, old):
    parts = adapter.footprints(path.read_text())
    fixed = {k: box(*v["body"]) for k, v in parts.items() if v["body"]}
    mates = {}
    if old:
        for k, v in description["interfaces"].items():
            if "axis" in v:
                u, w = v["axis"]
                a, b, c, d = v["box"]
                mates[k] = box(a-abs(u)*0.5, b-abs(w)*0.5, c+abs(u)*0.5, d+abs(w)*0.5)
    else:
        mates = {k: box(*v["continuous_sweep"]) for k, v in description["phoenix"].items()}
    return fixed, mates


def compare_cases(baseline, trial):
    guide = read(model.PAN)["recommended_neighbor_spacing_mm"]
    assert guide == 10
    zones = {}
    for ref in ("C12", "C13", "C25", "C26"):
        result = {}
        for tag, (fixed, mates) in (("original", baseline), ("current", trial)):
            target = fixed[ref]
            for other, footprint in fixed.items():
                if ref == other:
                    continue
                body = target.distance(footprint)
                plug = target.distance(mates[other]) if other in mates else None
                if min(body, plug if plug is not None else body) < guide:
                    result.setdefault(other, {})[tag] = dict(fixed=body, mated=plug)
        zones[ref] = result
    assert not any(set(entry) != {"original", "current"} for rows in zones.values() for entry in rows.values())
    return zones


def route_totals(path):
    totals = defaultdict(float)
    for segment in re.findall(r'\n\t\(segment\b.+?\n\t\)', path.read_text(), re.S):
        q = sx.loads(segment)
        totals[one(q, "net")[1]] += math.dist(one(q, "start")[1:], one(q, "end")[1:])
    return totals


def run():
    identity = read(IDENTITY)
    proof = read(TARGET)
    assert identity["candidate"] == proof["candidate"] == sha(OUT / BOARD)
    assert sha(SRC / BOARD) == identity["parent"] == LOCK
    old = changed(adapter.load_board(SRC / BOARD), identity["moves"])
    new = changed(adapter.load_board(OUT / BOARD), identity["moves"])
    text, count = centers(identity["moves"], old, new)
    cases = compare_cases(bodies(SRC / BOARD, read(BASE), True), bodies(OUT / BOARD, proof, False))
    for k, rows in cases.items():
        for ref, pair in rows.items():
            target = min(v for v in pair["current"].values() if v is not None)
            assert abs(target-proof["film_below_recommendation"][k][ref]) < 1e-6
    before, after = (route_totals(folder / BOARD) for folder in (SRC, OUT))
    assert before.keys() == after.keys()
    lengths = {k: [before[k], after[k]] for k in before if abs(before[k]-after[k]) > 1e-6}
    return text, tidy(dict(parent=LOCK, routed_lengths_including_branches=lengths, candidate=identity["candidate"], units="mm", changed_lands=count,
                       changed_slots=1, guideline=10.0, dimensions=model.PAN.name, below_guideline=cases,
                       physical_measurement=False, release=False, hardware_verified=False, operation_authorized=False))


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in (["--write"], ["--check"])
    table, result = run()
    for name, text in ((PADS, table), (CHECK, json.dumps(result, indent=2, sort_keys=True) + "\n")):
        if sys.argv[1] == "--write":
            name.write_text(text)
        assert text == name.read_text()
    print("movement.py", result["changed_lands"], "moved lands and 1 slot", result["candidate"][:12])
