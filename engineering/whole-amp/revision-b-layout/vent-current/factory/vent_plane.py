"""Construct only the centered Main full ground return. Require the serial guard."""
import gc
import os
from pathlib import Path
import sys
from vent_sources import (BASE,CACHE,CURRENT,E,HERE,LAYOUT,OUT,TARGET,digest,finish,load_trial,
                          pinned,read,sha,version,write)
from vent_geometry import RECORD


def stamp():
    return {str(f.relative_to(LAYOUT)):sha(f) for f in (RECORD,OUT/"main-audit.json",OUT/"main-geometry.json",
            HERE/"vent_sources.py",HERE/"vent_geometry.py",HERE/"vent_guard.py",HERE/"vent_plane.py",
            CURRENT/"plane.py",LAYOUT/"clearance/factory/hv_guard.py")}


def run(path,folder):
    assert __debug__ and os.getpid()==os.getsid(0) and os.nice(0)>=18
    assert os.environ.get("RENEGADE_MAIN_GUARD")==str(os.getppid())
    assert path.resolve().is_relative_to(CACHE.resolve()) and sha(path)==TARGET
    assert folder.resolve().parent==CACHE.resolve() and folder.name.startswith("MainVentPlane-")
    before = stamp()
    state = read(RECORD)
    assert state["inputs"]==pinned() and state["pcb_hash"]==TARGET
    board = load_trial(path)
    assert digest(board)==state["copper"]["trial"]
    prior = read(E/"main-plane.json")
    assert prior["pcb_hash"]==BASE and prior["solver_hash"]==sha(CURRENT/"plane.py")
    assert prior["revision"]==version()
    ref = prior["group"]
    assert ref["full_plane"] and ref["grid_mm"]==.075
    assert (ref["source"],ref["sink"])==("JM903.2","C901.2")
    model = finish(board)
    del board
    gc.collect()
    from plane import trial
    print("vent_plane.py  /  Main GND 0.075 mm, centered vents, split pairs",flush=True)
    q = trial(model,"main",.075)
    assert all(q[k]==ref[k] for k in ("net","source","sink","full_plane","grid_mm","calculation_A"))
    assert not q["warnings"] and q["residual"]<1.e-6 and abs(q["omitted_fraction"])<.0005
    assert before==stamp() and sha(path)==TARGET and state["inputs"]==pinned()
    write(folder/"main-plane.json",dict(pcb_hash=TARGET,tag="main",revision=version(),
            solver_hash=prior["solver_hash"],group=q,inputs=before,release=False,hardware_verified=False))


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))

