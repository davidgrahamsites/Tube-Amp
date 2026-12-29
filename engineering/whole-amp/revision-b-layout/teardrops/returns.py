"""Compare the FB-516 ground sheets on fitted and teardrop boards. Read-only CAD."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "mated-review"
SCREEN = HERE.parent / "return-screen"
sys.path.insert(0, str(SCREEN))
from check import boundaries, controls
from landmarks import changing, sheets
from project_tracks import project
from sheet import digest, load_board, planes, read, version


def reference_planes(board, layers):
    # A GND teardrop on a signal layer does not make it a return sheet.
    zones = [replace(z, fills={k: g for k, g in z.fills.items() if k in layers})
             for z in board.zones if z.net == "GND"]
    result = planes(replace(board, zones=zones))
    assert result.keys() == layers.keys()
    return result


def routes(board):
    return (sorted((t.net, t.layer, t.start, t.end, t.width) for t in board.tracks),
            sorted((v.net, v.x, v.y, v.drill, v.diameter) for v in board.vias),
            sorted((p.ref, p.number, p.net, p.x, p.y) for p in board.pads()))


def changes(board, ground):
    # Ignore KiCad item ordering. Match the via and its nearest ground barrel by position.
    return sorted((v["net"], v["center"], v["layers"], v["sheets"], v["barrel"])
                  for v in changing(board, ground))


def projections(board, ground):
    return {(r["net"], r["layer"], r["reference"]): r for r in project(board, ground)}


def restrictions(layer):
    return {width: sorted((tuple(r["box"]), r["area"]) for r in regions)
            for width, regions in layer["restrictions"].items()}


def compare(tag, candidate, record):
    src, before = read(tag)
    pcb, = (candidate / tag).glob("*.kicad_pcb")
    after = digest(pcb)
    assert before == record["hash"] and digest(pcb.with_suffix(".kicad_dru")) == record["rule_file"]
    dst = load_board(pcb)
    assert not dst.warnings and not dst.arcs, dst.warnings
    assert src.stackup == dst.stackup and routes(src) == routes(dst)
    assert src.edge.equals(dst.edge)
    p = planes(src)
    q = reference_planes(dst, p)
    a, b = sheets(src, p), sheets(dst, q)
    assert a["plated"] == b["plated"] == record["contacts"]["plated"]
    assert a["ground_vias"] == b["ground_vias"]
    layers = {}
    for layer, geom in p.items():
        first, last = restrictions(a["layers"][layer]), restrictions(b["layers"][layer])
        assert a["layers"][layer]["continuous"] and b["layers"][layer]["continuous"]
        assert first == restrictions(record["contacts"]["layers"][layer])
        layers[layer] = dict(continuous=True, added_mm2=q[layer].difference(geom).area,
                             removed_mm2=geom.difference(q[layer]).area,
                             before={w: len(v) for w, v in first.items()},
                             after={w: len(v) for w, v in last.items()})
        if first != last:
            layers[layer]["regions_box_mm_area_mm2"] = dict(before=first, after=last)
    references = changes(src, p)
    assert len(references) == len(record["reference_changes"])
    assert references == changes(dst, q)
    x, y = projections(src, p), projections(dst, q)
    assert x.keys() == y.keys()
    count = sum(v["runs"] for v in x.values())
    assert count == record["count"] == sum(v["runs"] for v in y.values())
    delta = []
    for key in sorted(x):
        if any(abs(x[key][k] - y[key][k]) > 1e-7 for k in ("missing", "worst")):
            delta.append(dict(net=key[0], layer=key[1], reference=key[2],
                              before=x[key], after=y[key]))
    gaps, rule = boundaries(dst, q, tag)
    assert rule == record["rule_file"] and gaps.keys() == record["bounds"].keys()
    assert digest(pcb) == after and digest(BASE / tag / pcb.name) == before
    return dict(fitted_sha256=before, candidate_sha256=after, rules_sha256=rule,
                ground_layers=layers, plated_returns=b["plated"],
                unchanged_reference_transfers=len(references), segments=count,
                projected_groups=len(x), changed_gap_groups=delta,
                minimum_pad_gap_mm={net: r["minimum"] for net, r in gaps.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=HERE.parent / "teardrop-review")
    parser.add_argument("--save", action="store_true", help="Replace the comparison receipt")
    args = parser.parse_args()
    source = SCREEN / "evidence/screen.json"
    original = json.loads(source.read_bytes())
    assert version() == original["inputs"] and controls() == original["controls"]
    boards = {}
    for tag in ("main", "power", "reverb"):
        item = compare(tag, args.candidate, original["boards"][tag])
        boards[tag] = item
        print(tag, item["segments"], "segments,", item["unchanged_reference_transfers"],
              "transfers,", len(item["changed_gap_groups"]), "changed groups", flush=True)
    evidence = dict(boards=boards, fb516_sha256=digest(source), loopviz=original["inputs"],
                    physical=False, release=False)
    path = HERE / "evidence/returns.json"
    text = json.dumps(evidence, sort_keys=True, indent=1, allow_nan=False) + "\n"
    if args.save:
        assert all(v["candidate_sha256"] != v["fitted_sha256"] for v in boards.values())
        path.write_text(text)
    if args.candidate.resolve() != BASE.resolve():
        assert path.read_text() == text
    else:
        assert all(not v["changed_gap_groups"] for v in boards.values())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    main()
