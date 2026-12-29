"""Refresh the isolated power maps. The active thermal files remain read-only."""
import argparse
import gc
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import numpy as np

from work import B1, CACHE, E, HERE, OUT, SOURCE, read, sha
from replay import build, CHECK
from mesh import compare, paths, changed_ports, foil_row, loads
sys.path.insert(0,str(B1 / "current"))
from adapter import actual, load_board, finish, version
from plane import trial

FILES = ("power-geometry.json", "power-ports.json", "power-ports.npz",
         "power-foil.json", "power-plane.json", "power-enable.json", "power-enable.npz",
         "branch-changes.json", "thermal-inputs.json")


def write(path, content):
    path.write_text(json.dumps(content,separators=(",",":"),allow_nan=False)+"\n")


def reserve():
    names = ["power-"+name+".json" for name in
             ("branches","geometry","ports","foil","enable","plane")]
    names.extend(["power-ports.npz","power-enable.npz"])
    code = ("adapter", "foil", "plane", "ports", "branches", "dissipation", "enable", "points")
    return {p.name:sha(p) for p in [E / n for n in names] + [CHECK, HERE/"mesh.py",
        HERE/"thermal.py", *[B1 / "current" / (n+(".json" if n=="points" else ".py")) for n in code]]}


def solve(board, record, stage):
    source, target = sha(SOURCE), sha(board)
    assert target == record["audit"]["board_hash"]
    old = actual("power")
    new = load_board(board)
    status = compare(old,new,record)
    model = finish(new)
    inputs = reserve()
    ref = read(E / "power-branches.json")
    assert ref["pcb_hash"] == source and version()==ref["revision"]
    audit = record["audit"]
    geom = loads("geometry",source,target)
    geom["parts"].update(audit["changed"])
    geom["audit_hash"] = sha(CHECK)
    write(stage / "power-geometry.json",geom)
    updates = paths(new,model,ref)
    for n,r in updates.items():
        print("branch",n,round(r["worst_mohm"],5),r["within_copper_budget"],flush=True)
    write(stage / "branch-changes.json",dict(pcb_hash=target,release=False,hardware_verified=False,
          groups=updates, revision=ref["revision"],source_hash=inputs["power-branches.json"]))
    foil = loads("foil",source,target)
    for name, group in updates.items():
        foil["groups"][name] = foil_row(model,name,foil,group)
    port = loads("ports",source,target)
    assert port["basis_file_hash"] == inputs["power-ports.npz"]
    bases = changed_ports(model,port,("B_RECT","B_RAW","B_SCREEN"))
    print("thermal.py  /  +5V plane and port map",flush=True)
    foil["groups"]["+5V"] = foil_row(model,"+5V",foil)
    bases.update(changed_ports(model,port,("+5V",)))
    with np.load(E / "power-ports.npz", allow_pickle=False) as previous:
        assert set(previous.files)==set(port["groups"])
        for key in previous.files:
            if key not in bases:
                assert key not in status["changed"]
                bases[key] = previous[key]
    path = stage / "power-ports.npz"
    np.savez_compressed(path,**bases)
    port["basis_file_hash"] = sha(path)
    write(stage / "power-ports.json",port)
    en = loads("enable",source,target)
    assert "CTRL_RAW" not in status["changed"] and en["basis_hash"]==inputs["power-enable.npz"]
    shutil.copyfile(E / "power-enable.npz",stage / "power-enable.npz")
    write(stage / "power-enable.json",en)
    del old, new, updates, bases
    gc.collect()
    print("thermal.py  /  full plane",flush=True)
    ground = trial(model,"power",.075)
    earlier = read(E / "power-plane.json")
    assert earlier["pcb_hash"]==source and earlier["solver_hash"]==inputs["plane.py"]
    assert not ground["warnings"] and ground["grid_mm"]==earlier["group"]["grid_mm"]
    plane = dict(pcb_hash=target,tag="power",revision=ref["revision"],
                 solver_hash=inputs["plane.py"], group=ground,release=False,hardware_verified=False)
    write(stage / "power-plane.json",plane)
    # The native transfer always replaces the ground row with the full-plane row.
    foil["groups"]["GND"] = {k:v for k,v in ground.items() if k not in ("tile_W","hole_W_by_layer")}
    foil["groups"]["GND"]["tiles_from"] = "power-plane.json"
    write(stage / "power-foil.json",foil)
    assert reserve() == inputs
    report = dict(pcb_hash=target, source_hash=source, revision=ref["revision"],
                  inputs=inputs, copper=status,
                  products={n:sha(stage / n) for n in FILES if n!="thermal-inputs.json"},
                  release=False, hardware_verified=False)
    write(stage / "thermal-inputs.json",report)


if __name__ == "__main__":
    print("thermal.py  /  one isolated power trial",flush=True)
    cli = argparse.ArgumentParser()
    cli.add_argument("--record", action="store_true")
    options = cli.parse_args()
    with TemporaryDirectory(prefix="J1109Tiles-",dir=CACHE) as work:
        data = Path(work)
        with build(False) as (source, receipt):
            solve(source,receipt,data)
        if options.record:
            for name in FILES:
                shutil.copyfile(data/name,OUT/name)
        else:
            for name in FILES:
                assert sha(data/name)==sha(OUT/name), name
    print("thermal.py  /  completed all power maps",flush=True)

