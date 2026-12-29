"""Pin the Main B1 control, split pair, centered vent and current reader identities."""
from contextlib import contextmanager
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
OUT = HERE.parent/"evidence"
LAYOUT = HERE.parents[1]
E = LAYOUT/"evidence"
NATIVE = LAYOUT/"native"
CURRENT = LAYOUT/"current"
CACHE = Path.home()/"Library/Caches/RenegadeEngineering/current"
CHECK = E/"main-vent-check.json"
AUDIT = E/"main-vent-audit.json"
GEO = E/"main-vent-geometry.json"
PATCH = E/"main-vent.patch"
BASE = "fb7a2117e9a5eb51bd2fbf00d526850912ee4fb0c6519491ba6e384e5721edaa"
TARGET = "90d03d2568bcf7835d53973fff4777e5dd72786807d3fdb926702aa3d55a391a"
SMALL = ("B_PRE","DR_CF","DR_FEED","DR_HALF","DR_K2","DR_K3","DR_P3")
CHANGED = (*SMALL,"GND")
sys.path.insert(0,str(CURRENT))
sys.path.insert(0,str(LAYOUT/"mating/factory"))
from adapter import actual,finish,load_board,pcb,read,sha,version
from mesh import digest


def write(file,data):
    file.write_text(json.dumps(data,separators=(",",":"),allow_nan=False)+"\n")


def pinned():
    assert __debug__ and not sys.flags.optimize
    assert sha(pcb("main"))==BASE and sha(PATCH)==read(CHECK)["patch_sha256"]
    check,audit,geo = read(CHECK),read(AUDIT),read(GEO)
    assert check["pcb"]==audit["pcb_hash"]==geo["pcb_hash"]==TARGET
    assert not any(q["release"] or q["hardware_verified"] for q in (check,audit,geo))
    assert geo["audit_hash"]==sha(AUDIT) and audit["source_hash"]==BASE
    assert check["checks"]==audit["checks"] and check["kicad"]=="10.0.6"
    assert all(v==0 for k,v in check["checks"].items() if k!="ignored")
    assert len(check["checks"]["ignored"])==4
    candidates = [NATIVE,E,pcb("main").parent]
    for receipt in (check,audit):
        for name,value in receipt["inputs"].items():
            assert any((folder/name).is_file() and sha(folder/name)==value for folder in candidates),name
    records = [CHECK,AUDIT,GEO,PATCH,E/"drive-pairs-check.json",E/"drive-pairs.patch",
               *[E/("main-"+key+".json") for key in ("native","geometry","audit","branches","foil","ports","plane")],
               E/"main-ports.npz"]
    src = [LAYOUT/"mating/factory/mesh.py",*[CURRENT/(name+".py") for name in
           ("adapter","foil","branches","dissipation","plane","ports")],CURRENT/"points.json"]
    return {f.name:sha(f) for f in records+src}


def materialize():
    for file,name in ((GEO,"main-geometry.json"),(AUDIT,"main-audit.json")):
        new = OUT/name
        if not new.exists():
            shutil.copyfile(file,new)
        assert sha(new)==sha(file)


@contextmanager
def candidate(file):
    before = pinned()
    if file is not None:
        path = file.resolve()
        assert path.is_relative_to(CACHE.resolve()) and sha(path)==TARGET
        yield path
        assert sha(path)==TARGET
    else:
        with TemporaryDirectory(dir=CACHE,prefix="MainVentReplay-") as work:
            root = Path(work)
            subprocess.run([sys.executable,"-B",str(NATIVE/"vent_build.py"),str(root)],check=True)
            assert read(root/"main-vent.json")==read(CHECK) and sha(root/PATCH.name)==sha(PATCH)
            path = root/"main-vent.kicad_pcb"
            assert sha(path)==TARGET
            yield path
            assert sha(path)==TARGET
    assert pinned()==before


def load_trial(path):
    assert sha(path)==TARGET and version()==read(E/"main-branches.json")["revision"]
    model = load_board(path)
    assert not model.stackup.defaults_used and len(model.copper_layers)==6
    assert len(model.pads())==366 and len(model.tracks)==618 and len(model.vias)==13
    assert [q.thickness_mm for q in model.stackup.copper]==[.070]+[.035]*4+[.070]
    assert abs(model.stackup.board_thickness_mm-1.6)<1.e-6
    return model

