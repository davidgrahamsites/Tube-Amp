"""Shorten the BRK_OUT route on In3. Preserve every component, via and rule."""
from pathlib import Path
import sys
from math import dist
import subprocess
import json

HERE = Path(__file__).resolve().parent
LAYOUT = HERE.parent
sys.path.insert(0, str(LAYOUT / "power-fit"))
from fit_native import Copper, BOARD, read, sha

ROOT = LAYOUT / "power-fit-review"
CONTROL = LAYOUT / "power-fit/evidence/project.json"
BASE = "cfe2a91bdc5812f9d2b137ae5ec4a42372fd972956c1a21f5a06fc30d4369f20"
EVIDENCE = HERE / "evidence"
NET = "BRK_OUT"
PRIOR = [
    ("In3", 2.8, [(326.625, 58.75), (323.5, 61.875), (323.5, 64.5),
                   (326.5, 67.5), (364.5, 67.5), (379, 53), (379, 42)]),
    ("In5", 0.3, [(329.5, 58.75), (326.625, 58.75)])]
TRIAL = [
    ("In3", 2.1, [(329.5, 58.75), (332.25, 61.5)]),
    ("In3", 5.0, [(332.25, 61.5), (338.15, 67.4), (358.5, 67.4), (379, 46.9), (379, 42)]),
    ("In5", 1.2, [(329.5, 58.75), (326.625, 58.75)])]
FLAGS = dict(release=False, hardware_verified=False, operation_authorized=False)


def lengths(paths):
    return [sum(dist(a, b) for a, b in zip(points, points[1:])) for layer, width, points in paths]


def lock():
    record = read(CONTROL)
    claim = record["candidate"]
    assert not record["release"]
    assert claim[str(BOARD)] == record["readback"]["board_hash"] == BASE
    assert all(sha(ROOT / k) == v for k, v in claim.items())
    return claim


def reroute(text):
    assert text == (ROOT / BOARD).read_text() and sha(ROOT / BOARD) == BASE
    copper = Copper(text)
    for layer, width, points in PRIOR:
        for start, end in zip(points, points[1:]):
            copper.drop(NET, layer, (*start, *end))
    for layer, width, points in TRIAL:
        copper.add(NET, layer, width, *points)
    assert len(copper.removed) == 7 and len(copper.pending) == 6
    return copper.finish()


def build(stage):
    assert stage.parent == LAYOUT and stage.name.startswith(".feedwidth-")
    assert not stage.is_symlink() and not any(stage.iterdir())
    for key in lock():
        dest = stage / key
        dest.parent.mkdir(exist_ok=True, parents=True)
        if key == str(BOARD):
            dest.write_text(reroute((ROOT / BOARD).read_text()))
        else:
            dest.write_bytes((ROOT / key).read_bytes())
    return stage / BOARD


def refill(cli, board):
    assert board.parent.parent.name.startswith(".feedwidth-") and board.parent.parent.parent == LAYOUT
    assert subprocess.check_output([cli, "version"], text=True).strip() == "10.0.6"
    report = board.parent.parent / "board.json"
    command = [cli, "pcb", "drc", "--severity-all", "--all-track-errors", "--exit-code-violations",
               "--refill-zones", "--save-board", "--schematic-parity", "--format", "json", "-o", report, board]
    run = subprocess.run(command, capture_output=True, text=True)
    data = read(report)
    assert run.returncode == 0, (run.stdout[-520:], run.stderr[-320:], data["violations"][:3])
    checks = {k:len(data[k]) for k in ("violations", "ignored_checks", "unconnected_items", "schematic_parity")}
    assert all(n == 0 for n in checks.values())
    assert data["included_severities"] == ["error", "warning", "exclusion"]
    return dict(kicad=data["kicad_version"], severities=data["included_severities"], **checks)

