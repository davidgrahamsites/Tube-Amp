"""Verify a repeat KiCad reload. Store only its line changes against the signed Power board."""
from pathlib import Path
from contextlib import contextmanager
from tempfile import TemporaryDirectory
import json,re,sys,subprocess
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
L=HERE.parent
FIT=L/"can-offset"
E=HERE/"evidence"
sys.path.insert(0,str(FIT))
import staging,separate
from staging import digest as sha,read,stage,run_drc,PCB
OLD=staging.SOURCE/PCB
MATCH=FIT/"evidence/checks.json"
DELTA=E/"diodes.patch"
META=E/"geometry.json"


def snapshot():
    doc=read(MATCH)
    assert doc["source_hash"]==sha(OLD) and doc["exit_code"]==0
    return doc


def restore(before,diff):
    src=before.splitlines(True)
    rows=diff.splitlines(True)
    assert rows[0].startswith(b"--- ") and rows[1].startswith(b"+++ ")
    result=[]
    i=0
    for line in rows[2:]:
        if line.startswith(b"@@"):
            full=re.match(rb"@@ -(\d+)(,\d+)? \+(\d+)(,\d+)? @@",line)
            first=int(full.group(1))-1
            assert first>=i
            result.extend(src[i:first])
            assert len(result)==int(full.group(3))-1
            i=first
        else:
            assert line[0:1] in (b"+",b"-",b" ")
            if line[0:1]!=b"+":
                assert line[1:]==src[i]
                i+=1
            if line[0:1]!=b"-":result.append(line[1:])
    return b"".join(result+src[i:])


def inputs():
    return {p.name:sha(p) for p in [Path(__file__),Path(staging.__file__),Path(separate.__file__),
                                     FIT/"overlay.py",MATCH,OLD]}


def check():
    staging.guard()
    doc=snapshot()
    receipt=read(META)
    assert receipt["inputs"]==inputs() and receipt["patch"]==sha(DELTA)
    assert receipt["trial"]==doc["refilled_hash"] and receipt["source"]==sha(OLD)
    assert not receipt["hardware_verified"] and not receipt["release"]
    return receipt


@contextmanager
def board():
    stamp=check()
    with TemporaryDirectory(dir=staging.CACHE,prefix="can-flow-") as folder:
        path=Path(folder)/PCB.name
        path.write_bytes(restore(OLD.read_bytes(),DELTA.read_bytes()))
        assert sha(path)==stamp["trial"]
        yield path
        assert sha(path)==stamp["trial"] and check()==stamp


def capture():
    s=snapshot()
    stamp=inputs()
    run=subprocess.run
    def longer(*args,**kw):
        return run(*args,**{**kw,"timeout":900})
    with stage() as (out,record,external):
        separate.apply(out)
        assert sha(out/PCB)==s["prefill_hash"]
        print("capture_board.py",sha(OLD)[:12],"running KiCad",flush=True)
        with patch.object(staging.subprocess,"run",longer):
            status,report=run_drc(out)
        assert status==0 and not any(report[k] for k in ["violations","unconnected_items","ignored_checks","schematic_parity"])
        assert sha(out/PCB)==s["refilled_hash"],sha(out/PCB)
        d=run(["/usr/bin/diff","-u",OLD,out/PCB],capture_output=True)
        assert d.returncode==1 and not d.stderr
        data=b"--- PowerControl_B.kicad_pcb\n+++ PowerControl_branch_trial.kicad_pcb\n"+d.stdout.split(b"\n",2)[2]
        assert restore(OLD.read_bytes(),data)==(out/PCB).read_bytes()
        assert len(data)<OLD.stat().st_size//4 and stamp==inputs()
    DELTA.write_bytes(data)
    result=dict(inputs=stamp,source=sha(OLD),trial=s["refilled_hash"],patch=sha(DELTA),
                kicad=report["kicad_version"],open_connections=0,violations=0,parity=0,release=False,hardware_verified=False)
    META.write_text(json.dumps(result,indent=1)+"\n")


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--capture"]:capture()
    else:assert sys.argv[1:]==["--check"]
    with board() as path:print("capture_board.py",sha(path),"checked",DELTA.stat().st_size)
