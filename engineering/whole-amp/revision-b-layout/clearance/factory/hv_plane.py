"""Run one existing Power full-plane model. Called only by the isolated guard."""
import os
from pathlib import Path
import sys
import gc
from hv_source import BASE,REF,HERE,LAYOUT,RESULT,SOURCE,read,sha,CACHE
from hv_build import CHECK,PATCH,GEO,manifest
from hv_losses import NAMES,verify
from spread_transfer import load_board,finish,version,digest,write


def sources():
    files = [CHECK,PATCH,GEO,REF/"thermal-inputs.json",RESULT/"inspection.json",
             LAYOUT/"current/plane.py",HERE/"hv_plane.py",HERE/"hv_guard.py"]
    return {str(p.relative_to(LAYOUT)):sha(p) for p in files}


def solve(path,folder):
    assert __debug__ and os.environ["RENEGADE_HV_GUARD"]==str(os.getppid())
    assert os.nice(0)>=18 and os.getsid(0)==os.getpid()
    assert folder.resolve().parent==CACHE.resolve() and folder.name.startswith("RenegadeHVGround-")
    assert path.resolve().is_relative_to(CACHE.resolve())
    stamp = sources()
    receipt = read(CHECK)
    previous = read(REF/"thermal-inputs.json")
    survey = read(RESULT/"inspection.json")
    original = read(REF/"power-plane.json")
    target = sha(path)
    assert target==receipt["audit"]["board_hash"]==read(GEO)["pcb_hash"]==verify()["pcb_hash"]
    assert receipt["inputs"]==manifest() and receipt["patch_sha256"]==sha(PATCH)
    assert previous["pcb_hash"]==original["pcb_hash"]==BASE and previous["source_hash"]==sha(SOURCE)
    assert previous["revision"]==version() and original["solver_hash"]==sha(LAYOUT/"current/plane.py")
    assert all(sha(REF/k)==v for k,v in previous["products"].items())
    assert original["group"]["grid_mm"]==.075 and original["group"]["full_plane"]
    board = load_board(path)
    assert [p.thickness_mm for p in board.stackup.copper]==[.07]+[.035]*6+[.07]
    assert not board.stackup.defaults_used and abs(board.stackup.board_thickness_mm-1.6)<1.e-7
    actual = digest(board)
    prior = previous["copper"]["trial"]
    assert len(actual)==115 and actual==survey["copper"] and set(actual)==set(prior)
    assert sorted(k for k in prior if actual[k]!=prior[k])==sorted((*NAMES,"GND"))
    model = finish(board)
    del board
    gc.collect()
    from plane import trial
    print("hv_plane.py  /  starting Power GND 0.075 mm",flush=True)
    ground = trial(model,"power",.075)
    assert not ground["warnings"] and ground["residual"]<1.e-6
    assert all(ground[k]==original["group"][k] for k in ("net","source","sink","grid_mm","calculation_A"))
    assert sources()==stamp and target==sha(path)
    write(folder/"power-plane.json",dict(pcb_hash=target,tag="power",revision=previous["revision"],
        solver_hash=original["solver_hash"],inputs=stamp,group=ground,hardware_verified=False,release=False))


if __name__=="__main__":
    solve(Path(sys.argv[1]),Path(sys.argv[2]))

