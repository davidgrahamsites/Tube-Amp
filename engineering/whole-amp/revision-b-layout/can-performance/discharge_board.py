"""Keep the narrow tangent, broad discharge run and rotated pads in one reversible test."""
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from pathlib import Path
import json,sys,subprocess
from capture_board import staging,read,sha,E,L,restore,stage,PCB,OLD
FOLDER=L/"can-redundancy"
sys.path.insert(0,str(FOLDER))
import wide
import bank
import tilt

ROT=FOLDER/"evidence/rotated-native.json"
DELTA=E/"discharge.patch"
NATIVE=E/"discharge.json"


def stamp():
    ctrl=read(ROT)
    assert ctrl["drc_exit"]==0 and ctrl["native"]=="59ce54c323c9b45c0b257f6ccb53f9164df5039e92abb8fb0bded590ce172538"
    assert ctrl["reference"]==bank.verify()["refilled_hash"]
    files=[Path(__file__),ROT,Path(staging.__file__),Path(wide.__file__),Path(tilt.__file__),Path(bank.__file__),
           Path(bank.separate.__file__),Path(bank.overlay.__file__),OLD]
    return {p.name:sha(p) for p in files}


def check():
    s=read(NATIVE)
    assert s["inputs"]==stamp() and s["patch"]==sha(DELTA) and s["source"]==sha(OLD)
    assert not any(s[k] for k in ["release","operation_authorized","hardware_verified","drc","ignored","open","parity"])
    assert s["kicad"]=="10.0.6" and s["neck"]==.32
    return s


@contextmanager
def board():
    z=check()
    with TemporaryDirectory(dir=staging.CACHE,prefix="trace-check-") as root:
        p=Path(root)/PCB.name
        p.write_bytes(restore(OLD.read_bytes(),DELTA.read_bytes()))
        assert sha(p)==z["trial"]
        yield p
        assert sha(p)==z["trial"] and check()==z


def capture():
    basis=stamp()
    assert wide.SELECTED==.32
    with stage() as (out,record,external):
        wide.prepare(out)
        target=out/PCB
        start=sha(target)
        print("discharge_board.py",start,"native rule and parity check",flush=True)
        report=bank.run(out)
        final=sha(target)
        print("discharge_board.py",final,flush=True)
        assert not any(report[q] for q in ["violations","unconnected_items","schematic_parity","ignored_checks"])
        d=subprocess.run(["/usr/bin/diff","-u",OLD,target],capture_output=True)
        assert d.returncode==1 and not d.stderr
        data=b"--- PowerControl_B.kicad_pcb\n+++ PowerControl_discharge.kicad_pcb\n"+d.stdout.split(b"\n",2)[2]
        assert restore(OLD.read_bytes(),data)==target.read_bytes()
        assert len(data)<OLD.stat().st_size*.5
        assert stamp()==basis
    assert not out.exists()
    DELTA.write_bytes(data)
    z=dict(source=sha(OLD),trial=final,before_fill=start,patch=sha(DELTA),inputs=basis,kicad=report["kicad_version"],
           drc=0,parity=0,ignored=0,open=0,neck=.32,hardware_verified=False,operation_authorized=False,release=False)
    NATIVE.write_text(json.dumps(z,indent=1)+"\n")


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--capture"]:capture()
    else:assert sys.argv[1:]==["--check"]
    with board() as p:print("discharge_board.py",sha(p),DELTA.stat().st_size,"byte patch verified",flush=True)
