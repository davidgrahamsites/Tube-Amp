"""Rebuild the three dependent patches in sequence. No board file leaves its context."""
import argparse
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
from hv_source import BASE, HERE, RESULT, LAYOUT, REF, SOURCE, CACHE, read, sha, spread_build as parent
from hv_plan import changeset, replacement, windows
from work import KICAD, KPY, inputs, source_checks, stage
from spread_build import apply_patch, command, save

PATCH = RESULT/"clearance.patch"
CHECK = RESULT/"checks.json"
GEO = RESULT/"power-geometry.json"
MATE = parent.replay
OUT = RESULT


def checkout(root):
    target = stage(root)
    mate,joint = read(MATE.CHECK),read(parent.CHECK)
    assert joint["audit"]["board_hash"]==BASE
    assert joint["patch_sha256"]==sha(parent.PATCH) and mate["patch_sha256"]==sha(MATE.PATCH)
    apply_patch(root,MATE.PATCH)
    assert all(sha(root/k)==v for k,v in mate["replay_byte_match_before_refill"].items())
    apply_patch(root,parent.PATCH)
    assert sha(target)==joint["new_before_refill"]
    return target


def patch(root,target):
    proposed = root/"local.new"
    proposed.write_text(replacement(target))
    generated = subprocess.run(["diff","-U3",str(target),str(proposed)],capture_output=True,text=True)
    assert generated.returncode==1 and not generated.stderr
    name = "power/"+SOURCE.name
    file = root/PATCH.name
    lines = generated.stdout.splitlines(keepends=True)
    file.write_text("--- a/"+name+"\n+++ b/"+name+"\n"+"".join(lines[2:]))
    apply_patch(root,file)
    assert sha(target)==sha(proposed)
    return file


def native(target,plan,windows):
    root = target.parent.parent
    reference = read(parent.CHECK)["erc_drc"]
    checks = {}
    for kind,suffix,action in [
            ("sch",".kicad_sch",["erc"]),
            ("pcb",".kicad_pcb",["drc","--all-track-errors","--schematic-parity",
                                 "--refill-zones","--save-board"])]:
        output = root/(kind+".json")
        run = command([KICAD,kind,*action,"--format","json","--exit-code-violations",
                       "--severity-all","-o",output,target.with_suffix(suffix)])
        data = read(output)
        row = dict(exit=run.returncode,severities=data["included_severities"])
        if kind=="sch":
            row.update(inherited_ignored=[k["key"] for k in data["ignored_checks"]],
                       sheets=len(data["sheets"]),violations=sum(len(s["violations"]) for s in data["sheets"]))
        else:
            row.update({k:len(data[k]) for k in ("violations","schematic_parity","unconnected_items","ignored_checks")})
        assert row==reference[kind] and row["exit"]==row["violations"]==0
        checks[kind] = row
    save(root/"inspect.json",dict(plan=plan,windows=windows))
    command([KPY,"-B",HERE/"hv_native.py",target])
    return checks,read(root/"audit.json")


def manifest():
    files = [MATE.CHECK,MATE.PATCH,parent.CHECK,parent.PATCH,parent.GEO,REF/"thermal-inputs.json",
             HERE/"hv_source.py",HERE/"hv_plan.py",HERE/"hv_build.py",HERE/"hv_native.py"]
    return {str(f.relative_to(LAYOUT)):sha(f) for f in files}


@contextmanager
def build(export=False):
    assert __debug__ and not sys.flags.optimize
    before = source_checks()
    assert before==read(MATE.CHECK)["inputs"]
    stamp = manifest()
    CACHE.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(prefix="RenegadeClearance-",dir=CACHE) as temp:
        root = Path(temp)
        target = checkout(root)
        delta = patch(root,target)
        if not export:
            assert delta.read_bytes()==PATCH.read_bytes()
        incoming = sha(target)
        old,new,plan = changeset()
        two = windows()
        checks,audit = native(target,plan,two)
        assert sha(target)==audit["board_hash"]
        assert all(sha(target.with_suffix(s))==sha(SOURCE.with_suffix(s)) for s in (".kicad_dru",".kicad_pro"))
        assert all(sha(root/k)==v for k,v in read(MATE.CHECK)["replay_byte_match_before_refill"].items()
                   if not k.endswith(".kicad_pcb"))
        assert stamp==manifest() and before==inputs()
        version = command([KICAD,"version"]).stdout.strip()
        assert version==read(parent.CHECK)["kicad_version"]
        receipt = dict(inputs=stamp,source_hash=BASE,patch_sha256=sha(delta),before_refill=incoming,
                       removed=old,added=new,windows=two,kicad_version=version,erc_drc=checks,audit=audit,
                       hardware_verified=False,release=False)
        if export:
            PATCH.write_bytes(delta.read_bytes())
            save(CHECK,receipt)
        assert receipt==read(CHECK)
        geometry = read(parent.GEO)
        geometry.update(pcb_hash=sha(target),audit_hash=sha(CHECK))
        if export:
            save(GEO,geometry)
        assert geometry==read(GEO)
        yield target,receipt
        assert stamp==manifest() and before==inputs() and sha(target)==audit["board_hash"]


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    args = cli.parse_args()
    print("hv_build.py  /  local In6.Cu exclusions and routed Power leaves",flush=True)
    with build(args.record) as (_,receipt):
        print(receipt["erc_drc"])

