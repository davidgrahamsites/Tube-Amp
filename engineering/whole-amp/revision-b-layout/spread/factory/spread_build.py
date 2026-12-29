"""Apply the frozen mating patch, then the track-only patch, in a private copy."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from spread_plan import BASE, HERE, MATE, OUT as BASE_OUT, RESULT, SOURCE, changes, read, replacement, sha
from work import CACHE, KICAD, KPY, inputs, source_checks, stage
import replay

command = replay.command
OUT = RESULT
assert Path(replay.__file__).resolve().parent==MATE/"factory"
PATCH = RESULT/"spread.patch"
CHECK = RESULT/"checks.json"
GEO = RESULT/"power-geometry.json"


def apply_patch(root,file):
    for flags in (["--check"],[]):
        replay.command(["git","apply","--whitespace=nowarn",*flags,file.resolve()],cwd=root)


def patch(base,target):
    revised = base/"copper.new"
    revised.write_text(replacement(target))
    diff = subprocess.run(["diff","-U3",str(target),str(revised)],capture_output=True,text=True)
    assert diff.returncode==1 and not diff.stderr
    label = "power/"+SOURCE.name
    file = base/PATCH.name
    file.write_text("--- a/"+label+"\n+++ b/"+label+"\n"+"".join(diff.stdout.splitlines(True)[2:]))
    apply_patch(base,file)
    assert sha(target)==sha(revised)
    return file


def verify_design(target,prior):
    checked = {}
    for kind,suffix,action in [
            ("sch",".kicad_sch",["erc"]),
            ("pcb",".kicad_pcb",["drc","--all-track-errors","--schematic-parity",
                                 "--refill-zones","--save-board"])]:
        result = target.parent.parent/(kind+".json")
        p = replay.command([KICAD,kind,*action,"--format","json","--exit-code-violations",
                            "--severity-all","-o",result,target.with_suffix(suffix)])
        record = read(result)
        info = dict(exit=p.returncode,severities=record["included_severities"])
        if kind=="sch":
            info.update(inherited_ignored=[v["key"] for v in record["ignored_checks"]],
                        sheets=len(record["sheets"]),
                        violations=sum(len(s["violations"]) for s in record["sheets"]))
        else:
            for k in ("violations","schematic_parity","unconnected_items","ignored_checks"):
                info[k] = len(record[k])
        assert info==prior["erc_drc"][kind] and info["exit"]==info["violations"]==0
        checked[kind] = info
    native = replay.command([KPY,"-B",HERE/"spread_native.py",target])
    assert native.returncode==0
    return checked,read(target.parent.parent/"spread-audit.json")


def save(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


@contextmanager
def build(export=False):
    assert __debug__ and not sys.flags.optimize
    prior = read(replay.CHECK)
    assert prior["patch_sha256"]==sha(replay.PATCH)
    assert prior["audit"]["board_hash"]==BASE
    deps = [replay.PATCH,replay.CHECK,BASE_OUT/"alternative.json",BASE_OUT/"power-geometry.json",
            MATE/"factory/layout.json", HERE/"spread_plan.py", HERE/"spread_native.py",Path(__file__)]
    def manifest():
        return {str(p.relative_to(MATE.parent)):sha(p) for p in deps}
    before = manifest()
    originals = source_checks()
    assert originals==prior["inputs"]
    CACHE.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(prefix="RenegadeSpread-",dir=CACHE) as temp:
        root = Path(temp)
        target = stage(root)
        apply_patch(root,replay.PATCH)
        first = prior["replay_byte_match_before_refill"]
        assert first=={k:sha(root/k) for k in first}
        proposed = patch(root,target)
        if not export:
            assert proposed.read_bytes()==PATCH.read_bytes()
        initial = sha(target)
        receipt,audit = verify_design(target,prior)
        assert audit["board_hash"]==sha(target)
        assert sha(target.with_suffix(".kicad_pro"))==sha(SOURCE.with_suffix(".kicad_pro"))
        assert sha(target.with_suffix(".kicad_dru"))==sha(SOURCE.with_suffix(".kicad_dru"))
        assert all(sha(root/k)==v for k,v in first.items() if not k.endswith(".kicad_pcb"))
        version = replay.command([KICAD,"version"]).stdout.strip()
        assert version==prior["kicad_version"]
        removed,added,_ = changes()
        data = dict(inputs=before, base_filled=BASE, base_before_refill=first["power/"+SOURCE.name],
                    new_before_refill=initial, patch_sha256=sha(proposed), kicad_version=version,
                    removed=removed, added=added, erc_drc=receipt, audit=audit,
                    hardware_verified=False, release=False)
        if export:
            assert originals==inputs() and before==manifest()
            PATCH.write_bytes(proposed.read_bytes())
            save(CHECK,data)
        assert read(CHECK)==data
        geometry = read(BASE_OUT/"power-geometry.json")
        geometry.update(unchanged_rows_from=sha(SOURCE), pcb_hash=sha(target), audit_hash=sha(CHECK))
        if export:
            save(GEO,geometry)
        assert read(GEO)==geometry
        yield target,data
        assert sha(target)==audit["board_hash"] and before==manifest() and originals==inputs()


if __name__=="__main__":
    print("spread_build.py  /  copper-only replay after the frozen plug patch",flush=True)
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    args = cli.parse_args()
    with build(args.record) as (_,checks):
        print(checks["erc_drc"],flush=True)

