"""Update only five small net models. Never call a plane solver."""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

for name in ("VECLIB_MAXIMUM_THREADS","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS",
             "MKL_NUM_THREADS","NUMEXPR_MAX_THREADS"):
    os.environ[name] = "1"
import numpy as np
from spread_plan import BASE, E, HERE, LAYOUT, MATE, OUT as PARENT, RESULT, SOURCE, read, sha
from spread_build import CACHE, CHECK, GEO, build
from mesh import changed_ports, digest, foil_row
sys.path.insert(0,str(LAYOUT/"current"))
from adapter import finish, load_board, version
from branches import solve

CHANGED = ("B_RAW","B_RECT","HV_B","HV_MID_A","HV_MID_B")
SIGNED = ("B_RAW","B_RECT")
MANIFEST = "thermal-inputs.json"


def inputs():
    prior = read(PARENT/MANIFEST)
    assert prior["pcb_hash"]==BASE and prior["source_hash"]==sha(SOURCE)
    assert all(sha(PARENT/n)==h for n,h in prior["products"].items())
    power = {n:sha(E/n) for n in prior["inputs"] if n.startswith("power-")}
    assert all(prior["inputs"][n]==v for n,v in power.items())
    code = {p.name:sha(p) for p in [MATE/"factory/mesh.py",CHECK,HERE/"spread_transfer.py",
            *[LAYOUT/"current"/f for f in ("adapter.py","branches.py","foil.py","ports.py","dissipation.py",
                                          "plane.py","enable.py","points.json")]]}
    assert all(v==prior["inputs"][n] for n,v in code.items() if n not in ("checks.json","spread_transfer.py"))
    return {**power,**code,"mating_manifest":sha(PARENT/MANIFEST)}


def update(board,reduced,name,group):
    cases = []
    amp,h = group["amp"],group["cell_mm"]
    assert min(t.width for t in reduced.tracks if t.net==name)>=3*h
    for item in group["paths"]:
        source,dest = item["source"],item["sink"]
        row = dict(source=source,sink=dest)
        for key,model,barrel in (("nominal",board,20),("reduced",reduced,15)):
            trial = solve(model,name,source.split("+"),dest.split("+"),amp,h,barrel)
            assert not trial["warnings"] and trial["residual"]<1.e-6
            row[key] = trial
        cases.append(row)
    maximum = max(c["reduced"]["mohm"] for c in cases)
    print("spread_transfer.py",name,len(cases),"paths",round(maximum,6),"mohm",flush=True)
    return dict(group,paths=cases,worst_mohm=maximum,within_copper_budget=maximum<group["budget_mohm"])


def rekey(filename,target,field="pcb_hash"):
    data = read(PARENT/filename)
    assert data[field]==BASE
    data.update(unchanged_rows_from=BASE)
    data[field] = target
    return data


def write(path,data):
    path.write_text(json.dumps(data,separators=(",",":"),allow_nan=False)+"\n")


def transfer(path,receipt,stage):
    stamp = inputs()
    source = read(PARENT/MANIFEST)
    assert path.resolve().is_relative_to(CACHE.resolve()) and sha(path)==receipt["audit"]["board_hash"]
    target = sha(path)
    assert version()==source["revision"] and read(GEO)["pcb_hash"]==target
    new = load_board(path)
    assert [v.thickness_mm for v in new.stackup.copper]==[.07]+[.035]*6+[.07]
    assert not new.stackup.defaults_used and abs(new.stackup.board_thickness_mm-1.6)<1.e-7
    hashes = digest(new)
    baseline = source["copper"]["reference"]
    previous = source["copper"]["trial"]
    assert set(hashes)==set(previous)==set(baseline) and len(hashes)==115
    delta = sorted(k for k in hashes if hashes[k]!=previous[k])
    print("spread_transfer.py  /  geometry changes from mating",delta,flush=True)
    assert delta==sorted(CHANGED)
    assert all(hashes[n]==previous[n] for n in ("GND","+5V","CTRL_RAW","+12V"))
    status = dict(reference=baseline,trial=hashes,changed=sorted(n for n in hashes if hashes[n]!=baseline[n]))
    reduced = finish(new)
    branch = rekey("branch-changes.json",target)
    foil = rekey("power-foil.json",target)
    for n in CHANGED:
        row = update(new,reduced,n,branch["groups"][n])
        branch["groups"][n] = row
        foil["groups"][n] = foil_row(reduced,n,foil,row)
    ports = rekey("power-ports.json",target)
    assert ports["basis_file_hash"]==sha(PARENT/"power-ports.npz")
    assert set(ports["groups"]) & set(delta)==set(SIGNED)
    bases = changed_ports(reduced,ports,SIGNED)
    with np.load(PARENT/"power-ports.npz",allow_pickle=False) as old:
        assert set(old.files)==set(ports["groups"])
        for key in old.files:
            if key not in bases:
                assert key not in delta
                bases[key] = old[key]
    np.savez_compressed(stage/"power-ports.npz",**bases)
    ports["basis_file_hash"] = sha(stage/"power-ports.npz")
    plane = rekey("power-plane.json",target)
    enable = rekey("power-enable.json",target,"geometry_hash")
    assert enable["basis_hash"]==sha(PARENT/"power-enable.npz")
    shutil.copyfile(PARENT/"power-enable.npz",stage/"power-enable.npz")
    shutil.copyfile(GEO,stage/GEO.name)
    for name,row in (("power-plane.json",plane),("power-enable.json",enable),("power-foil.json",foil),
                     ("power-ports.json",ports),("branch-changes.json",branch)):
        write(stage/name,row)
    assert stamp==inputs()
    data = dict(pcb_hash=target, source_hash=sha(SOURCE), revision=source["revision"], inputs=stamp,
                copper=status, mating_source=BASE, changes_since_mating=delta,
                products={n:sha(stage/n) for n in source["products"]},release=False, hardware_verified=False)
    write(stage/MANIFEST,data)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record",action="store_true")
    parser.add_argument("--checked-board",type=Path)
    args = parser.parse_args()
    obtain = nullcontext((args.checked_board,read(CHECK))) if args.checked_board else build(False)
    with TemporaryDirectory(prefix="RenegadeSpreadMaps-",dir=CACHE) as tmp:
        stage = Path(tmp)
        with obtain as (source,report):
            transfer(source,report,stage)
        from spread_verify import verify
        verify(stage)
        for name in [*read(stage/MANIFEST)["products"],MANIFEST]:
            if args.record and name!=GEO.name:
                shutil.copyfile(stage/name,RESULT/name)
            assert sha(stage/name)==sha(RESULT/name)

