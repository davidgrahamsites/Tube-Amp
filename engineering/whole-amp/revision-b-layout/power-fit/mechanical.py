"""Read the issued board. Test real part sizes, plug projections, entry and slot geometry."""
from collections import defaultdict
from itertools import combinations
from math import dist, hypot, pi
from pathlib import Path
import sys
import json

from shapely.affinity import translate
from shapely.geometry import box, Point

from fit_native import D, L, OUT, SRC, BOARD, LOCK, EVIDENCE, MANIFEST, GEOMETRY, read, sha

Q = L / "board-fit"
sys.path.insert(0, str(Q))
import native as adapter
import power as model
from study import tidy

BASE = Q / "power.json"
RECEIPT = EVIDENCE / "project.json"
IDENTITY = EVIDENCE / "identity.json"
SPECS = D / "parts.json"
TARGET = EVIDENCE / "mechanical.json"


def connectors(board):
    result = defaultdict(dict)
    for pad in board.pads():
        if pad.ref.startswith("J") and pad.kind == "thru_hole":
            result[pad.ref][pad.number] = (pad.x, pad.y)
    return result


def minimum(shape, bodies, ref):
    return min((shape.distance(other), name) for name, other in bodies.items() if name != ref)


def resistors(board, parts, bodies, definitions):
    record = {}
    for ref, key in (("R801", "AC03"), ("R802", "AC03"), ("R803", "SQP10A"), ("R804", "SQP10A")):
        spec = definitions[key]
        a, b = sorted((p for p in board.pads() if p.ref == ref), key=lambda p: p.number)
        pitch = hypot(b.x - a.x, b.y - a.y)
        x, y = (a.x + b.x)/2, (a.y + b.y)/2
        length, width, height = spec["maximum_case"]
        dx, dy = (length/2, width/2) if abs(a.y - b.y) < 1e-6 else (width/2, length/2)
        footprint = box(x-dx, y-dy, x+dx, y+dy)
        yard = box(*parts[ref]["yard"])
        assert yard.contains(footprint) and bodies[ref].buffer(1e-7).contains(footprint)
        assert abs(spec["pitch"] - pitch) < 1e-6
        if key == "SQP10A":
            assert bodies[ref].equals_exact(footprint, 1e-6)
        lead = spec["largest_lead"]
        free = (pitch - length)/2
        step = spec["coating_trial"]
        radius = spec["trial_center_radius"]
        remainder = free - step - radius
        assert min(a.drill, b.drill) > lead and remainder > 0
        bodies[ref] = footprint
        record[ref] = dict(mpn=spec["mpn"], xy=[[a.x, a.y], [b.x, b.y]], pitch=pitch,
            max_body=footprint.bounds, max_height=height, end_run=free, coating_trial=step,
            center_radius=radius, trial_straight=remainder, arc_length=pi*radius/2,
            holes=[a.drill, b.drill], diameter_allowance=min(a.drill, b.drill)-lead,
            pad_annulus=min(min(g.size)-g.drill for g in (a, b))/2,
            edge_gap=board.edge.exterior.distance(footprint))
    for ref, row in record.items():
        row["nearest_case"] = minimum(bodies[ref], bodies, ref)
        assert row["nearest_case"][0] > 0
    return record


def plug_motion(plugs, links, bodies, definition):
    # The offset interpolates continuously. Take the entire union, which is rectangular.
    stress, checks = {}, {}
    for ref, plug in plugs.items():
        u, v = links[ref]["axis"]
        d = definition["phoenix_shift"]
        stress[ref] = translate(plug, -u*d, -v*d).union(translate(plug, u*d, v*d)).envelope
    worst = sorted((a.distance(b), i, j) for (i, a), (j, b) in combinations(stress.items(), 2))
    for ref, shape in stress.items():
        overlap = {k: model.bounds(shape, body) for k, body in bodies.items()
                   if ref != k and shape.intersection(body).area > 1e-7}
        known = definition["under_plugs"]
        assert set(overlap) <= set(known), (ref, overlap)
        limits = {k: 12 - known[k] for k in overlap}
        assert all(d > 0 for d in limits.values())
        checks[ref] = dict(nominal=plugs[ref].bounds, continuous_sweep=shape.bounds,
                           axis=links[ref]["axis"], overlaps_xy=overlap, trial_height_gap=limits,
                           nearest_plug=minimum(shape, stress, ref))
    assert all(gap > 0 for gap, _, _ in worst)
    return stress, checks, worst


def jst_motion(pins, parts, links, bodies, plugs, definition):
    result = {}
    shapes = {}
    for k, link in links.items():
        family = link["family"]
        if family not in ("VH2", "X2", "X3", "PH2"):
            continue
        a, b, c, d = parts[k]["body"]
        x, y = pins[k]["1"]
        along_x = abs(y - pins[k]["2"][1]) < 1e-5
        if family == "VH2":
            r = definition["VH"]["bilateral"]
            shape = box(a, y - r, c, y + r) if along_x else box(x - r, b, x + r, d)
            assert abs((c-a if along_x else d-b) - 7.86) < 1e-6
        else:
            spare = definition["shroud_trial"]
            shape = box(a, b-spare, c, d+spare) if along_x else box(a-spare, b, c+spare, d)
        shapes[k] = shape
        result[k] = dict(family=family, projection=shape.bounds,
                         nearest_fixed=minimum(shape, bodies, k),
                         nearest_phoenix=minimum(shape, plugs, k), mated_height=link["height"])
    for k, s in shapes.items():
        result[k]["nearest_jst"] = minimum(s, shapes, k)
    return result, shapes


def spacing(holes, parts, bodies, plugs, stress, rest, film):
    gaps = {}
    for a, b in (("J1104", "C27"), ("J1105", "C26"), ("JP026", "R803"),
                 ("JP026", "C27"), ("JP027", "J1104")):
        fixed = bodies[b]
        gaps[a + "_to_" + b] = [v[a].distance(fixed) for v in (plugs, stress)]
        assert gaps[a + "_to_" + b][1] > 0
    gaps["J1104_to_JP027_plug"] = [v["J1104"].distance(v["JP027"]) for v in (plugs, stress)]
    for a, b in (("JC033", "R802"), ("JC032", "R802"), ("JC022", "D208"),
                 ("J1112", "R220"), ("J1112", "R229")):
        gaps[a + "_to_" + b] = [bodies[a].distance(bodies[b]), rest[a].distance(bodies[b])]
        assert min(gaps[a + "_to_" + b]) > 0
    pairs = {}
    for a in ("C12", "C13", "C25", "C26"):
        pairs[a] = {k: bodies[a].distance(s) for k, s in {**bodies, **stress, **rest}.items()
                    if k != a and bodies[a].distance(s) < film["recommended_neighbor_spacing_mm"]}
    return gaps, pairs


def compute(path, digest):
    assert read(MANIFEST)["boards"]["power"]["board_hash"] == read(GEOMETRY)["pcb_hash"] == LOCK
    assert sha(path) == digest
    base = read(BASE)
    assert base["hash"] == sha(SRC / BOARD) == LOCK
    data = read(SPECS)
    board = adapter.load_board(path)
    assert not board.arcs and not board.warnings
    parts = adapter.footprints(path.read_text())
    assert len(parts) == 215
    bodies = {k: box(*p["body"]) for k, p in parts.items() if p["body"]}
    pk = read(model.SCOPE)
    film = read(model.PAN)
    assert pk["sq"]["length"][2] == data["SQP10A"]["maximum_case"][0]
    pins = connectors(board)
    links, plugs = model.terminal_envelopes(parts, pins, pk)
    assert set(links) == set(base["interfaces"]) and len(pins) == 26
    ratings = resistors(board, parts, bodies, data)
    stress, primaries, pairs = plug_motion(plugs, links, bodies, data)
    mates, rest = jst_motion(pins, parts, links, bodies, stress, data)
    slots = model.slot_study(board, parts)
    assert sum(map(len, slots.values())) == 20
    for k, rows in tidy(slots).items():
        for before, after in zip(base["slots"][k], rows, strict=True):
            for key in ("length", "width", "gap_to_own_land", "pad_air", "ideal_surface_lower"):
                assert before[key] == after[key]
            assert after["nonowner_body"][0] > 0
            if k != "J1105":
                assert before["shape_bounds"] == after["shape_bounds"]
    metrics, limits = spacing(slots, parts, bodies, plugs, stress, rest, film)
    access = model.withdrawal(plugs, parts)
    assert tidy(access) == base["j1109"]
    assert len(mates) + len(primaries) + 1 == 26
    for row in mates.values():
        assert min(row[k][0] for k in ("nearest_jst", "nearest_phoenix", "nearest_fixed")) > 0, row
    for ref in ratings:
        ratings[ref]["nearest_mate"] = minimum(bodies[ref], {**stress, **rest}, ref)
        assert ratings[ref]["nearest_mate"][0] > 0
    files = [BASE, MANIFEST, GEOMETRY, model.PAN, model.SCOPE, model.SWEEP,
             Q / "native.py", Q / "power.py", Q / "lid.py", Q / "section.json", SPECS,
             model.lid.HARNESS, Path(__file__)]
    return tidy(dict(physical_measurements=False, release=False, hardware_verified=False,
        operation_authorized=False, units="board mm", candidate=digest, parent=LOCK,
        sources={str(p.relative_to(L.parent.parent)): sha(p) for p in files},
        interfaces={k: a["family"] for k, a in links.items()}, slots=slots, resistors=ratings,
        phoenix=primaries, phoenix_pairs=pairs, jst=mates, J1109=access, gaps=metrics,
        film_recommendation_mm=film["recommended_neighbor_spacing_mm"], film_below_recommendation=limits,
        power_to_tails=base["power_to_tails"], seated_headroom=base["seated_headroom"],
        entry_headroom=base["entry_headroom"]))


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in (["--write"], ["--check"])
    digest = read(RECEIPT)["readback"]["board_hash"]
    assert digest == read(IDENTITY)["candidate"]
    result = compute(OUT / BOARD, digest)
    payload = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if sys.argv[1] == "--write":
        TARGET.write_text(payload)
    assert payload == TARGET.read_text()
    print("mechanical.py", len(result["interfaces"]), "interfaces", result["gaps"])
