"""Compare DC loss in copper between the two isolated routed board geometries."""
import argparse
import csv
import json
import sys

from work import B1, CACHE, OUT, SOURCE, read, sha

sys.path.insert(0, str(B1 / "current"))
from adapter import RHO, actual, finish, load_board, version
from ports import CIRCUITS, response
from ground import region
from loopviz.solver.dc import LoopError

RECORD = OUT / "copper.json"
LEDGER = B1.parent / "revision-b/evidence/conductor-ledger.csv"
POINTS = B1 / "current/points.json"
SAMPLE_PITCH = (.10, .075)


def ports():
    labels = read(POINTS)["power"]
    pairs = {name: labels[name].split() for name in ("HV_A", "HV_B", "HV_MID_A", "HV_MID_B")}
    pairs.update({n: CIRCUITS["power"][n].split() for n in ("B_RECT", "B_RAW", "B_SCREEN")})
    pairs["BIAS_MIN"] = labels["BIAS_MIN"].split()
    return pairs


def matrix(board, pitch):
    answer = {}
    for net, labels in ports().items():
        print("losses.py", pitch, net, flush=True)
        group, _ = response(board, net, labels, pitch)
        answer[net] = group
    return answer


def drop(row, sink):
    k = row["sinks"].index(sink)
    return row["terminal_ohm"][k][k]


def summarize(data):
    rows = {}
    for leg, pin in (("A", "D4.1"), ("B", "D6.1")):
        r = sum(data["HV_" + part + leg]["terminal_ohm"][0][0] for part in ("", "MID_"))
        r += drop(data["B_RECT"], pin)
        rows[leg] = dict(milliohm=r*1000, millivolt_at_0_5_A=r*500, milliwatt_at_0_5_A=r*250)
    return rows


def run(target, receipt):
    assert target.resolve().is_relative_to(CACHE.resolve()) and target.name == SOURCE.name
    assert sha(target) == receipt["audit"]["board_hash"]
    assert sha(SOURCE) == receipt["inputs"][SOURCE.name]
    assert set(ports()) | {"GND"} == set(receipt["audit"]["copper"]["rerouted_nets"])
    with LEDGER.open(encoding="utf-8-sig") as f:
        duty = {r["net"]: (float(r["assumed_A"]), float(r["allowed_mohm"]))
                for r in csv.DictReader(f) if r["drawing"] == "power" and r["net"] in ports()}
    assert all(v == ((.1,100.) if n=="BIAS_MIN" else (.5,200.)) for n,v in duty.items())
    assert set(duty) == set(ports())
    files = [B1 / "current" / name for name in ("ports.py", "adapter.py", "foil.py", "dissipation.py", "ground.py")]
    meta = dict(source=sha(SOURCE), target=sha(target), loopviz=version(),
                inputs={p.name: sha(p) for p in files + [LEDGER, POINTS]}, temp_C=80,
                resistivity_ohm_mm2_per_m=RHO, outer_um=60, inner_um=30, plating_um=15,
                current_and_drop_limits_A_mohm=duty, trace_width_fraction=.8, release=False, hardware_verified=False)
    candidate = load_board(target)
    reference = actual("power")
    assert candidate.stackup == reference.stackup
    for name, board in (("B1", reference), ("trial", candidate)):
        model = finish(board)
        meta[name] = []
        for pitch in SAMPLE_PITCH:
            rows = matrix(model, pitch)
            meta[name].append(dict(step_mm=pitch, legs=summarize(rows), ports=rows))
        meta[name+"_returns"] = []
        for radius in (4., 7.):
            for start,end in (("C29.2","J1107.1"), ("C30.2","C29.2"), ("R503.2","R440.2")):
                try:
                    row = region(model, name, start, end, radius, .075)
                    for key in ("tile_W", "hole_W_by_layer"):
                        del row[key]
                except LoopError as failure:
                    # Discarded copper can break a path that exists on the full board.
                    if str(failure) != "excitation terminals are not connected through copper":
                        raise
                    row = dict(source=start, sink=end, radius_mm=radius, grid_mm=.075,
                               clipped_graph_disconnected=True)
                meta[name+"_returns"].append(row)
    return json.loads(json.dumps(meta, allow_nan=False))


if __name__ == "__main__":
    print("losses.py  /  J1109 two mesh DC comparison", flush=True)
    from replay import build
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    options = parser.parse_args()
    with build(False) as (target, receipt):
        result = run(target, receipt)
    if options.record:
        RECORD.write_text(json.dumps(result, indent=2) + "\n")
    else:
        assert read(RECORD) == result

