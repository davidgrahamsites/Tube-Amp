"""Construct only the wide Main full ground return. Require the serial guard."""
import gc
import os
from pathlib import Path
import sys
from wide_sources import (BASE,CACHE,CURRENT,E,HERE,LAYOUT,OUT,TARGET,digest,finish,load_trial,
                          pinned,read,sha,version,write)
from wide_sources import RECORD,CENTER,FIRST


def stamp():
    return {str(f.relative_to(LAYOUT)):sha(f) for f in (RECORD,OUT/"main-audit.json",OUT/"main-geometry.json",
            HERE/"wide_sources.py",HERE/"wide_geometry.py",HERE/"wide_guard.py",HERE/"wide_plane.py",
            CURRENT/"plane.py",LAYOUT/"clearance/factory/hv_guard.py")}


def run(path,folder):
    assert __debug__ and os.getpid()==os.getsid(0) and os.nice(0)>=18
    assert os.environ.get("RENEGADE_WIDE_GUARD")==str(os.getppid())
    assert path.resolve().is_relative_to(CACHE.resolve()) and sha(path)==TARGET
    assert folder.resolve().parent==CACHE.resolve() and folder.name.startswith("MainWidePlane-")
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
    prior_trial = read(CENTER/"main-plane.json")
    assert prior_trial["pcb_hash"]==FIRST and prior_trial["solver_hash"]==prior["solver_hash"]
    assert prior_trial["group"]["grid_mm"]==ref["grid_mm"]
    del prior_trial
    model = finish(board)
    del board
    gc.collect()
    from plane import trial
    print("wide_plane.py  /  Main GND 0.075 mm, wide vents, split pairs",flush=True)
    q = trial(model,"main",.075)
    assert all(q[k]==ref[k] for k in ("net","source","sink","full_plane","grid_mm","calculation_A"))
    assert not q["warnings"] and q["residual"]<1.e-6 and abs(q["omitted_fraction"])<.0005
    assert before==stamp() and sha(path)==TARGET and state["inputs"]==pinned()
    write(folder/"main-plane.json",dict(pcb_hash=TARGET,tag="main",revision=version(),
            solver_hash=prior["solver_hash"],group=q,inputs=before,release=False,hardware_verified=False))


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))
