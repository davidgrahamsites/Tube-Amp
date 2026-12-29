"""Reopen the filled patch with KiCad. Compare actual copper, contacts and fixed geometry."""
from collections import Counter
import json
from pathlib import Path
import sys

from work import ALTERNATE, BASE_LAND, B1, CACHE, E, PLAN, SOURCE, read, sha

sys.path.insert(0, str(B1 / "native"))
from survey import feature, k
import validate


def key(row):
    return tuple([row[0]] + [round(v, 5) for v in row[1:]])


def contour(board):
    return Counter((tuple(k.ToMM(d.GetStart())), tuple(k.ToMM(d.GetEnd())))
                   for d in board.GetDrawings() if d.GetLayer() == k.Edge_Cuts)


def actual_copper(board, baseline, plan):
    layers = [k.F_Cu] + [getattr(k, f"In{i}_Cu") for i in range(1, 7)] + [k.B_Cu]
    assert board.GetCopperLayerCount() == 8
    assert [board.GetLayerName(i) for i in layers] == baseline["layers"]
    routes = read(E / "power-routing.json")
    traces, vias = [], []
    for t in board.GetTracks():
        net = t.GetNetname()
        if isinstance(t, k.PCB_VIA):
            vias.append([net, *k.ToMM(t.GetPosition()), k.ToMM(t.GetWidth(k.F_Cu)), k.ToMM(t.GetDrillValue())])
        else:
            traces.append([net, layers.index(t.GetLayer()), *k.ToMM(t.GetStart()),
                           *k.ToMM(t.GetEnd()), k.ToMM(t.GetWidth())])
    deleted = set(plan["remove_track_indices"])
    assert len(deleted) == len(plan["remove_track_indices"])
    wanted = [row for i, row in enumerate(routes["tracks"]) if i not in deleted] + plan["tracks"]
    assert Counter(map(key, wanted)) == Counter(map(key, traces))
    assert Counter(map(key, routes["vias"])) == Counter(map(key, vias))
    return dict(layers=baseline["layers"], tracks=len(traces), vias=len(vias), removed=len(deleted),
                added=len(plan["tracks"]), rerouted_nets=sorted(set(t[0] for t in plan["tracks"])))


def land_assignment(feature):
    return Counter((pad[0], pad[1]) for pad in feature["pads"])


def close(a, b):
    return len(a) == len(b) and all(abs(x-y) < .000005 for x, y in zip(a, b))


def survey(file):
    assert file.resolve().is_relative_to(CACHE.resolve()) and file.name == SOURCE.name
    board = k.LoadBoard(str(file))
    plan = read(PLAN)
    baseline = read(E / "power-geometry.json")
    assert baseline["pcb_hash"] == sha(SOURCE)
    profile = baseline["outline"]
    edges = Counter((tuple(a), tuple(b)) for a, b in zip(profile, profile[1:] + profile[:1]))
    assert edges == contour(board)
    old = baseline["parts"]
    refs = {fp.GetReference(): fp for fp in board.GetFootprints()}
    parts = {ref: feature(fp) for ref, fp in refs.items()}
    assert len(parts) == 212 and set(parts) == set(old)
    changed = {}
    for name in sorted(parts):
        one, two = old[name], parts[name]
        assert land_assignment(one) == land_assignment(two), name
        if name not in plan["origins"] or name == "J1109":
            assert one == two, (name, one, two)
        else:
            xyz = plan["origins"][name]
            assert close(two["origin"][:2], xyz[:2]), name
            assert (two["origin"][2] - xyz[2]) % 360 == 0, name
            changed[name] = two
        if name in ("D3", "D4", "D5", "D6"):
            assert str(refs[name].GetFPID().GetLibItemName()) == ALTERNATE.split(":")[1]
            assert [r[0] for r in two["pads"]] == ["1", "2"]
            assert all(close(r[4:6] + r[7:9], [2.6,2.6,1.7,1.7]) for r in two["pads"])
            assert abs(two["pads"][1][2] - two["pads"][0][2] - 20.32) < .000005
    assert all(p.Reference().IsVisible() for p in refs.values())
    silk = Counter(board.GetLayerName(p.Reference().GetLayer()) for p in refs.values())
    assert sum(silk.values()) == 212
    report = dict(board_hash=sha(file), changed=changed, header=parts["J1109"],
                  footprint_count=len(parts), fixed=len(parts) - len(changed),
                  holes={n:p["origin"] for n,p in parts.items() if n.startswith("H")},
                  copper=actual_copper(board, baseline, plan), edges_unchanged=len(edges),
                  legends_by_face=dict(silk), pads=sum(len(p["pads"]) for p in parts.values()))
    audit = read(E / "power-audit.json")
    src = read(E / "power-source.json")
    for name in ("D3", "D4", "D5", "D6"):
        assert src["positions"][name]["footprint"] == BASE_LAND
        src["positions"][name]["footprint"] = ALTERNATE
    d = read(E / "power-native.json")
    d["markings"] = read(file.parent.parent.parent / "native/marks.json")
    origins = {n:p["origin"] for n,p in old.items()}
    origins.update(plan["origins"])
    pins = validate.placement(board, d, src, {"origins": origins})
    for key, value in pins.items():
        if key != "labels":
            assert value == audit[key], (key, value, audit[key])
    routes = read(E / "power-routing.json")
    deleted = set(plan["remove_track_indices"])
    routes["tracks"] = [row for i,row in enumerate(routes["tracks"]) if i not in deleted] + plan["tracks"]
    native = validate.copper(board, routes)
    assert [(p["layer"],p["name"]) for p in native["planes"]] == [
        (p["layer"],p["name"]) for p in audit["planes"]]
    rules = [z for z in board.Zones() if z.GetIsRuleArea()]
    assert len(rules) == 2
    report.update(connectivity=pins, rule_zones=len(rules), j1109_mark=d["markings"]["pin_one"]["J1109"])
    report["copper"].update(native)
    return report


if __name__ == "__main__":
    print("inspect_board.py  /  reload the isolated J1109 board", flush=True)
    source = Path(sys.argv[1])
    result = survey(source)
    (source.parent.parent / "survey.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result["copper"], flush=True)

