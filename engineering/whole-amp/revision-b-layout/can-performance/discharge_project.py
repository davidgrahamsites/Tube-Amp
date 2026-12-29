"""Create the independent C30 KiCad project once. Re-check the published design without saving it."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,shutil,json,subprocess
from capture_board import staging,PCB,read,sha,L,E
import discharge_board as study
sys.path.insert(0,str(L/"native"))
import review_power as prior

DEST=L/"discharge-review"
REPORT=E/"project.json"
CONTRACT="""# {title}

Board integration owns this review candidate.

## Inputs
Use the signed Power project and the independent C30 feed from the can-performance folder.

## Process
Keep all 26 sheets, the local library, the rule files and the filled board together. Check the saved project with can-performance/discharge_project.py --check. Keep both the earlier Power project and the original B1 project intact.

## Outputs
Review the two B_RAW discharge paths and the B_SCREEN and GND changes around D510 and D511. Keep fabrication and power on hold.

## Human check
Follow R546 to the positive C30 pad. Check the short neck and the broad run. Trace R501 back to C29. Check both diode bodies, the plug and the cable in three dimensions.
"""


def plan():
    original=staging.guard()
    receipt=study.check()
    assert sha(Path(prior.__file__))==original["dependencies"]["native/review_power.py"]
    assert subprocess.check_output([staging.CLI,"version"],text=True).strip()==original["kicad"]=="10.0.6"
    assert prior.OUT==staging.SOURCE and prior.TARGET==PCB and prior.content(prior.OUT)==original["candidate"]
    assert receipt["source"]==original["board_hash"]
    files={**original["candidate"],str(PCB):receipt["trial"]}
    assert [k for k,h in files.items() if h!=original["candidate"][k]]==[str(PCB)]
    return original,files


def install(root,files):
    with study.board()as board:
        for name,value in files.items():
            path=root/name
            path.parent.mkdir(exist_ok=True,parents=True)
            source=board if name==str(PCB) else staging.SOURCE/name
            assert sha(source)==value
            shutil.copyfile(source,path)
    assert prior.content(root)==files
    for folder in (Path("."),PCB.parent,Path("library"),prior.LAND.parent):
        title="Power and Control discharge review" if folder in (Path("."),PCB.parent) else "Power discharge library"
        (root/folder/"CONTEXT.md").write_text(CONTRACT.format(title=title))


def inspect(root,original,files):
    assert not root.is_symlink() and root.parent==L
    assert not any(p.name.endswith((".lock",".lck")) for p in root.rglob("*"))
    checks,refs=prior.inspect(root,files,dict(erc_drc=original["checks"]))
    assert len(refs)==7 and [s.replace("/power-review/","/"+root.name+"/")for s in original["libraries"]]==refs
    assert checks["pcb"]["ignored_checks"]==checks["pcb"]["unconnected_items"]==0
    assert len(checks["sch"]["inherited_ignored"])==4 and checks["sch"]["sheets"]==26
    assert prior.content(root)==files
    return checks,refs


def run(build):
    original,files=plan()
    if not DEST.exists():
        assert build and not REPORT.exists()
        with TemporaryDirectory(dir=L,prefix=".discharge-review-")as path:
            temp=Path(path)
            install(temp,files)
            inspect(temp,original,files)
            assert not DEST.exists()
            temp.rename(DEST)
    checks,links=inspect(DEST,original,files)
    result=dict(assembly="Power and Control with independent C30 discharge",kicad=original["kicad"],
       code=sha(Path(__file__)),parent=sha(staging.META),patch=sha(study.NATIVE),
       candidate=files,changed=[str(PCB)],board_hash=files[str(PCB)],libraries=links,checks=checks,
       main_changed=False,reverb_changed=False,hardware_verified=False,operation_authorized=False,release=False)
    assert plan()==(original,files)
    if build and not REPORT.exists():REPORT.write_text(json.dumps(result,indent=1)+"\n")
    assert read(REPORT)==result
    print("discharge_project.py",len(files),result["board_hash"],checks,flush=True)


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in (["--stage"],["--check"])
    run(sys.argv[1]=="--stage")
