"""Compare native schematic exports, every physical land, route inventory and edge."""
from collections import Counter
import math
import subprocess
from xml.etree import ElementTree

from loopviz.io.base import load_board

from fit_native import BOARD, STEM, SRC, LOCK, OLD, NEW, sha
from fit import POSITIONS


def export(cli, root, temp, tag):
    dest = temp / (tag + ".xml")
    subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", dest,
                    root / STEM.with_suffix(".kicad_sch")], check=True, capture_output=True)
    doc = ElementTree.parse(dest)
    nodes = [((pin.get("ref"), pin.get("pin")), net.get("name"))
             for net in doc.findall(".//nets/net") for pin in net.findall("node")]
    parts = [(comp.get("ref"), [comp.findtext("value"), comp.findtext("footprint"),
              comp.findtext("fields/field[@name='MPN']")]) for comp in doc.findall(".//components/comp")]
    assert len(dict(nodes)) == len(nodes)
    assert len(dict(parts)) == len(parts)
    return dict(nodes), dict(parts)


def rotated_parts(original):
    expected = dict(original)
    for r in ("R803", "R804"):
        assert original[r] == ["8.2", "Renegade_B1:" + OLD, "SQP10AJB-8R2"]
        expected[r] = ["8.2", "Renegade_B1:" + NEW, "SQP10AJB-8R2"]
    for r in ("R801", "R802"):
        assert original[r] == ["3", "Renegade_B1:AC03_P22", "AC03000003008JAC00"]
    return expected


def lands(board):
    return Counter((p.ref, p.number, p.net, p.kind, p.shape, p.size, p.drill, tuple(p.layers))
                   for p in board.pads())


def placements(board):
    rows = {k.ref: (k.x, k.y, k.angle, k.side, k.value) for k in board.footprints}
    assert len(rows) == len(board.footprints)
    return rows


def check_coordinates(a, b):
    old, now = placements(a), placements(b)
    assert old.keys() == now.keys()
    changed = {ref for ref in old if old[ref] != now[ref]}
    assert changed == POSITIONS.keys(), (changed, POSITIONS.keys())
    for ref in changed:
        assert now[ref][:3] == POSITIONS[ref] and now[ref][3:] == old[ref][3:]
    assert now["H4"][:2] == (3.7, 72.2)
    # Check every fixed pad and each moved pad after its specified rigid transform.
    def signature(board, expected):
        result = []
        for p in board.pads():
            x, y = p.x, p.y
            if expected and p.ref in POSITIONS:
                ref = p.ref
                u, v, angle = old[ref][:3]
                a0, b0, turn = POSITIONS[ref]
                t = math.radians(angle - turn)
                x, y = (a0 + (p.x-u)*math.cos(t) - (p.y-v)*math.sin(t),
                        b0 + (p.x-u)*math.sin(t) + (p.y-v)*math.cos(t))
                if ref in ("R803", "R804") and p.number == "2":
                    x, y = a0 + 56*math.cos(math.radians(turn)), b0 - 56*math.sin(math.radians(turn))
            result.append((p.ref, p.number, round(x, 6), round(y, 6)))
        return Counter(result)
    left, right = signature(a, True), signature(b, False)
    assert left == right, (left-right, right-left)
    return {ref: [old[ref][:3], now[ref][:3]] for ref in sorted(changed)}


def challenge(pins, specs, expected):
    trials = []
    for r in POSITIONS:
        for k in (key for key in pins if key[0] == r):
            trials.append(({**pins, k: "WRONG"}, specs))
    for r in ("R803", "R804"):
        for index, bad in enumerate(("82", "Renegade_B1:" + OLD, "UNVERIFIED")):
            wrong = specs[r][:]
            wrong[index] = bad
            trials.append((pins, {**specs, r: wrong}))
    for changed in trials:
        assert changed != expected
    return len(trials)


def inspect(cli, candidate, temp):
    assert sha(SRC / BOARD) == LOCK
    a, b = (load_board(folder / BOARD) for folder in (SRC, candidate))
    assert not a.warnings and not b.warnings and not b.arcs
    before, old_parts = export(cli, SRC, temp, "before")
    pins, parts = export(cli, candidate, temp, "after")
    expected = before, rotated_parts(old_parts)
    assert (pins, parts) == expected
    assert lands(a) == lands(b)
    assert b.edge.equals(a.edge)
    moves = check_coordinates(a, b)
    sites = [q for q in b.pads() if q.number]
    assert len(sites) == 546 and len({(q.ref, q.number) for q in sites}) == 525
    assert all(pins[q.ref, q.number] == q.net for q in sites)
    nc = {f"{k}.{p}": v for (k, p), v in pins.items() if v.startswith("unconnected-")}
    assert all(f"J1104.{k}" in nc for k in (2, 4))
    assert len(b.zones) == len(a.zones)
    assert len(b.vias) == len(a.vias) + 1
    return dict(parent=LOCK, candidate=sha(candidate / BOARD), schematic_pins=len(pins),
                schematic_parts=len(parts), physical_sites=len(sites), unique_board_pins=525,
                footprints=len(b.footprints), moves=moves, parts={k: parts[k] for k in sorted(POSITIONS)},
                fixed_h4=placements(b)["H4"][:2], no_connects=nc, unchanged_outline=True,
                tracks=[len(a.tracks), len(b.tracks)], vias=[len(a.vias), len(b.vias)], zones=len(b.zones),
                faults_detected=challenge(pins, parts, expected)), b
