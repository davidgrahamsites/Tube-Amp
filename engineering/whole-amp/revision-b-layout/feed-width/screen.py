"""Measure BRK_OUT and both U5 paths using LoopViz with the existing 25 milliohm limit."""
import sys
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from width import LAYOUT, HERE, BOARD, CONTROL, BASE, ROOT, NET, EVIDENCE, FLAGS, build, refill, lengths
from width import PRIOR, TRIAL, read, sha, lock

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_MAX_THREADS",
             "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[name] = "1"
sys.path[:0] = [str(LAYOUT / p) for p in ("spread/factory", "mating/factory", "current")]
from spread_transfer import update
from adapter import load_board, finish, version
from mesh import digest

BRANCHES = LAYOUT / "evidence/power-branches.json"
HOLD = LAYOUT / "installed-heat/evidence/breaker.json"
NAMES = (NET, "U5_FEED_MID", "U5_FILTERED_IN")


def solve(board, names):
    groups = read(BRANCHES)["groups"]
    output = {}
    reduced = finish(board)
    for name in names:
        q = groups[name]
        assert q["amp"] == 0.25 and q["budget_mohm"] == 25.0
        output[name] = {}
        for cell in (q["cell_mm"], 0.05):
            row = update(board, reduced, name, dict(q, cell_mm=cell))
            assert row["within_copper_budget"] and row["worst_mohm"] <= 22.0
            output[name][str(cell)] = row
    return output


def control():
    previous = read(HOLD)
    assert previous["trial"] == BASE and previous["source"] == sha(BRANCHES)
    assert version() == previous["revision"] == read(BRANCHES)["revision"]
    source = previous["paths"]
    for step in ("0.075", "0.05"):
        q = source[NET]["trial-" + step]
        assert q["worst_mohm"] > 25.0 and not q["within_copper_budget"]
    return {name:{k[6:]: v["worst_mohm"] for k,v in source[name].items()
                  if k.startswith("trial-")} for name in NAMES}


def distribution(a, b):
    def area(board):
        zone, = [q for q in board.zones if q.net == "+5V"]
        assert set(zone.fills) == {"In3.Cu"}
        return zone.fills["In3.Cu"]

    def copper(board):
        return sorted((t.net, t.layer, t.width, t.start, t.end)
                      for t in board.tracks if t.net != NET)

    assert copper(a) == copper(b)
    old, new = area(a), area(b)
    changed = old.symmetric_difference(new)
    assert not changed.is_empty
    gained, lost = new.difference(old).area, old.difference(new).area
    assert abs((new.area - old.area) - (gained - lost)) < 1e-5
    print("screen.py +5V fill gain", gained, "loss", lost, "bounds", changed.bounds, flush=True)
    return dict(layer="In3.Cu", original_mm2=old.area, proposed_mm2=new.area,
                restored_mm2=gained, removed_mm2=lost, bounds_mm=changed.bounds)


def inspect(path):
    original, proposed = (load_board(f) for f in (ROOT / BOARD, path))
    assert not proposed.warnings and not proposed.arcs
    assert not proposed.stackup.defaults_used
    assert [v.thickness_mm for v in proposed.stackup.copper] == [.07] + [.035]*6 + [.07]
    assert abs(proposed.stackup.board_thickness_mm-1.6) < 1e-6
    assert proposed.edge.equals(original.edge)
    assert len(proposed.tracks) + 1 == len(original.tracks)
    assert original.vias == proposed.vias and original.pads() == proposed.pads()
    before, after = digest(original), digest(proposed)
    assert set(before) == set(after)
    changed = [k for k in before if before[k] != after[k]]
    assert sorted(changed) == ["+5V", NET], changed
    five = distribution(original, proposed)
    return proposed, dict(nets_checked=len(before), changed=changed,
                          pads=len(proposed.pads()), vias=len(proposed.vias),
                          tracks=len(proposed.tracks), plus_five=five, fixed={k: after[k] for k in (
                          "GND", "+12V", "CTRL_RAW", "U5_FEED_MID", "U5_FILTERED_IN")})


def preliminary():
    with TemporaryDirectory(dir=LAYOUT, prefix=".feedwidth-") as d:
        pcb = build(Path(d))
        print("screen.py unfilled trial", sha(pcb), flush=True)
        board = load_board(pcb)
        print(control(), flush=True)
        solve(board, [NET])



def run(cli, check):
    import json
    baseline = control()
    claim = lock()
    with TemporaryDirectory(dir=LAYOUT, prefix=".feedwidth-") as d:
        stage = Path(d)
        path = build(stage)
        token = sha(path)
        print("screen.py native refill", token, flush=True)
        checks = refill(cli, path)
        candidate = sha(path)
        assert candidate == "4bf7a5ee38d10ccb138a0d64a85fabec639f199164eabc7bd79aa8493522bd1b"
        print("screen.py checked candidate", candidate, flush=True)
        board, changes = inspect(path)
        rows = solve(board, NAMES)
        assert sha(path) == candidate and claim == lock()
        assert all(sha(stage / k) == v for k, v in claim.items() if k != str(BOARD))
        receipt = dict(parent=BASE, project=sha(CONTROL), unfilled=token, candidate=candidate,
            factory=sha(HERE / "width.py"), screen=sha(Path(__file__)), inputs=sha(BRANCHES),
            failed_screen=sha(HOLD), kicad=checks, copper=changes, revision=version(),
            control_mohm=baseline, original=PRIOR, changed=TRIAL,
            original_lengths_mm=lengths(PRIOR), changed_lengths_mm=lengths(TRIAL),
            paths=rows, target_mohm=22.0, limit_mohm=25.0, **FLAGS)
        report = EVIDENCE / "screen.json"
        text = json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n"
        if not check:
            report.write_text(text)
        assert report.read_text() == text
        print("screen.py", candidate, "all seven paths passed both grids", flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[2:] in (["--write"], ["--check"])
    run(sys.argv[1], sys.argv[2] == "--check")
