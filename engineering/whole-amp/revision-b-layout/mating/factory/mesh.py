"""Reuse an original LoopViz row only when every contributing feature matches."""
from collections import defaultdict
from hashlib import sha256
import json
from math import isfinite

from work import B1, E, OUT, SOURCE, read, sha


def digest(board):
    rows = defaultdict(list)
    for item in (board.pads() + board.tracks + board.arcs + board.vias):
        if not item.net or item.net.startswith("unconnected-("):
            continue
        fields = {k:v for k,v in vars(item).items() if k!="geom"}
        fields["shape_hash"] = sha256(item.geom.normalize().wkb).hexdigest()
        rows[item.net].append(json.dumps(fields, sort_keys=True))
    for zone in board.zones:
        for layer,polygon in zone.fills.items():
            if zone.net:
                rows[zone.net].append(layer + sha256(polygon.normalize().wkb).hexdigest())
    return {name:sha256(json.dumps(sorted(pieces)).encode()).hexdigest()
            for name,pieces in sorted(rows.items())}


def compare(original, candidate, receipt):
    assert candidate.stackup == original.stackup
    assert candidate.edge == original.edge
    a,b = digest(original),digest(candidate)
    changed = [n for n in a if a[n]!=b[n]]
    assert set(a)==set(b) and len(a)==115
    assert set(changed) == set(receipt["audit"]["copper"]["rerouted_nets"]) | {"+5V"}, changed
    print("mesh.py  /  changed nets", changed, flush=True)
    return dict(reference=a, trial=b, changed=changed)


def loads(prefix, reference, trial):
    data = read(E / ("power-"+prefix+".json"))
    key = "geometry_hash" if prefix=="enable" else "pcb_hash"
    assert data[key] == reference
    data["unchanged_rows_from"] = reference
    data[key] = trial
    return data


def paths(raw, model, spec):
    from branches import solve
    groups = {}
    for net in ("HV_A", "HV_B", "HV_MID_A", "HV_MID_B", "B_RECT", "B_RAW", "B_SCREEN", "BIAS_MIN"):
        old = spec["groups"][net]
        amp, h = old["amp"],old["cell_mm"]
        print("mesh.py",net,amp,h,flush=True)
        cases = []
        for row in old["paths"]:
            start,end = row["source"], row["sink"]
            path = dict(source=start,sink=end)
            for label,stack,wall in (("nominal",raw,20),("reduced",model,15)):
                path[label] = solve(stack,net,start.split("+"),end.split("+"),amp,h,wall)
                assert not path[label]["warnings"]
            cases.append(path)
        high = max(p["reduced"]["mohm"] for p in cases)
        groups[net] = dict(old, paths=cases,worst_mohm=high,
                           within_copper_budget=high<old["budget_mohm"])
    return groups


def foil_row(board, net, original, spec=None):
    from foil import analyze
    old = original["groups"][net]
    basis = None
    if spec:
        basis = next(p["reduced"]["mohm"] for p in spec["paths"]
                     if (p["source"],p["sink"])==(old["source"],old["sink"]))
    job = (net,old["source"],old["sink"],net,old["calculation_A"],old["grid_mm"],basis,old["method"])
    record = analyze("power",board,job)
    assert not record["warnings"] and isfinite(record["mohm"])
    record["allocated"] = old["allocated"]
    return record


def changed_ports(board, metadata, names):
    from ports import response
    maps = {}
    for name in names:
        old = metadata["groups"][name]
        labels = [old["anchor"], *old["sinks"]]
        print("mesh.py port solve",name,labels,old["grid_mm"],flush=True)
        updated,table = response(board,name,labels,old["grid_mm"])
        assert updated["elements"] == [tuple(pair) for pair in old["elements"]]
        metadata["groups"][name] = updated
        maps[name] = table
    return maps

