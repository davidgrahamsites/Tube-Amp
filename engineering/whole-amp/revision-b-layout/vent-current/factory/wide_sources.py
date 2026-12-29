"""Bind the wide relief to the exact centered run, native evidence and B1 control."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from vent_sources import (BASE,CACHE,CHANGED as CENTER_CHANGES,CURRENT,E,HERE,LAYOUT,NATIVE,OUT as CENTER,
    TARGET as FIRST,digest,finish,load_board,pcb,pinned as parent_inputs,read,sha,version,write)

OUT = HERE.parent/"wider"
CHECK = E/"main-wide-check.json"
AUDIT = E/"main-wide-audit.json"
GEO = E/"main-wide-geometry.json"
RECORD = OUT/"copper.json"
TARGET = "8971c4f5af52ac223e80ad680006b1fac3e22fc84e2771b5373509498d20ffb4"
PREDECESSOR = "b9ce2556378077378d4d041ea27b8a7c6cf5427fa823e6199ad6dadb3a535f00"
SMALL = ("COIL_CH","DR_BASS_BOTTOM","DR_BASS_TOP","DR_FEED","DR_K3","DR_TONE","DR_TREBLE_TOP")
DELTA = (*SMALL,"GND")
CHANGED = tuple(sorted(set(CENTER_CHANGES)|set(DELTA)))


def pinned():
    original = parent_inputs()
    via = CENTER/"thermal-inputs.json"
    assert sha(via)==PREDECESSOR
    parent = read(via)
    assert parent["pcb_hash"]==FIRST and parent["source_hash"]==BASE
    assert all(parent["inputs"][name]==value for name,value in original.items())
    assert all(sha(CENTER/name)==value for name,value in parent["products"].items())
    assert parent["inputs"]["copper.json"]==sha(CENTER/"copper.json")
    check,audit,geo = read(CHECK),read(AUDIT),read(GEO)
    assert check["pcb"]==audit["pcb_hash"]==geo["pcb_hash"]==TARGET
    assert not any(q["release"] or q["hardware_verified"] for q in (check,audit,geo,parent))
    assert geo["audit_hash"]==sha(AUDIT) and audit["source_hash"]==BASE
    assert audit["checks"]==check["checks"]==read(CENTER/"main-audit.json")["checks"]
    assert check["kicad"]=="10.0.6" and check["fill_radius_mm"]==3.65
    assert check["drive"]==read(E/"main-vent-check.json")["drive"]
    for receipt in (check,audit):
        for name,value in receipt["inputs"].items():
            assert any((d/name).is_file() and sha(d/name)==value for d in (NATIVE,E,pcb("main").parent)),name
    return dict(original,center_manifest=PREDECESSOR,**{q.name:sha(q) for q in (CHECK,AUDIT,GEO)})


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
        with TemporaryDirectory(dir=CACHE,prefix="MainWideReplay-") as work:
            root = Path(work)
            subprocess.run([sys.executable,"-B",str(NATIVE/"vent_wide.py"),str(root)],check=True)
            assert read(root/"wider/main-wide.json")==read(CHECK)
            path = root/"wider/main-wide.kicad_pcb"
            assert sha(path)==TARGET
            yield path
            assert sha(path)==TARGET
    assert pinned()==before


def load_trial(path):
    assert sha(path)==TARGET and version()==read(E/"main-branches.json")["revision"]
    model = load_board(path)
    assert not model.stackup.defaults_used and len(model.copper_layers)==6
    assert len(model.pads())==366 and len(model.tracks)==632 and len(model.vias)==13
    assert [q.thickness_mm for q in model.stackup.copper]==[.070]+[.035]*4+[.070]
    assert abs(model.stackup.board_thickness_mm-1.6)<1.e-6
    return model
