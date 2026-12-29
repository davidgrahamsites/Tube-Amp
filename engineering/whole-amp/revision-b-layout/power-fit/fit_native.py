"""Read and write only the declared KiCad objects in a fresh Power review copy."""
import hashlib
import json
from pathlib import Path
import re
from uuid import NAMESPACE_URL, uuid5

import sexpdata as sx

D = Path(__file__).resolve().parent
L = D.parent
SRC = L / "boards-review"
OUT = L / "power-fit-review"
EVIDENCE = D / "evidence"
STEM = Path("power/PowerControl_B")
BOARD = STEM.with_suffix(".kicad_pcb")
OLD = "SQP10_P42"
NEW = "SQP10_P56"
PRETTY = Path("library/Renegade_B1.pretty")
SYMBOL = Path("library/B1_power.kicad_sym")
LOGIC = Path("power/14_logic.kicad_sch")
MANIFEST = L / "board-set/evidence/project.json"
GEOMETRY = L / "board-heat/evidence/power-geometry.json"
LOCK = "7c8d1b6e07e4ad4878d5c5103e7521cc573b3dd897fe6d162d468069976f0196"
HOLD = ("Review only. Hold purchase, fabrication, assembly, connection and operation. "
        "No bench result or safety approval.")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def inputs():
    """Copy only the signed Power files and its referenced board-set footprints."""
    claim = read(MANIFEST)["candidate"]
    assert LOCK == sha(SRC / BOARD) == claim[str(BOARD)]
    names = re.findall(r'\(footprint "Renegade_B1:([^"]+)"', (SRC / BOARD).read_text())
    files = {Path(k) for k in claim if k.startswith("power/")} | {SYMBOL}
    files.update(PRETTY / (k + ".kicad_mod") for k in names)
    hashes = {str(k): sha(SRC / k) for k in sorted(files)}
    assert hashes == {k: claim[k] for k in hashes}
    return hashes


def children(root, key):
    return [c for c in root if isinstance(c, list) and str(c[0]) == key]


def one(root, key):
    obj, = children(root, key)
    return obj


def footprint(board, ref):
    pivot = board.index('(property "Reference" "' + ref + '"')
    start = board.rindex("\n\t(footprint", 0, pivot) + 2
    end = board.index("\n\t)", pivot) + 3
    return board[start:end]


def native_id(key):
    return str(uuid5(NAMESPACE_URL, f"renegade/power-fit/{key}"))


class Copper:
    """Edit segments by net, layer and old start point. Leave all others intact."""
    def __init__(self, board):
        self.sections = {}
        self.pending = []
        self.removed = []
        self.board = board
        for item in re.findall(r'\n\t\(segment\b.+?\n\t\)', board, re.S):
            node = sx.loads(item)
            index = (one(node, "net")[1], one(node, "layer")[1], tuple(one(node, "start")[1:]))
            self.sections.setdefault(index, []).append((item, tuple(one(node, "end")[1:])))

    def drop(self, net, layer, *points):
        for start in points:
            variants = self.sections[(net, layer + ".Cu", start[:2])]
            (item, end), = [v for v in variants if len(start) < 4 or v[1] == start[2:]]
            assert item in self.board
            self.board = self.board.replace(item, "", 1)
            self.removed.append([net, layer, start[:2], end])

    def add(self, net, layer, width, *points):
        for a, b in zip(points, points[1:]):
            dx, dy = (round(abs(x - y), 6) for x, y in zip(a, b))
            assert (not dx or not dy or dx == dy) and dx + dy > 0, (net, a, b)
            self.pending.append(f'(segment (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) '
                f'(width {width}) (layer "{layer}.Cu") (net "{net}") '
                f'(uuid "{native_id((net, layer, a, b))}"))')

    def via(self, net, x, y):
        self.pending.append(f'(via (at {x} {y}) (size 0.95) (drill 0.4) (layers "F.Cu" "B.Cu") '
                            f'(net "{net}") (uuid "{native_id((net, x, y))}"))')

    def finish(self):
        i = self.board.index("\n\t(segment")
        return self.board[:i] + "\n\t" + "\n\t".join(self.pending) + self.board[i:]
