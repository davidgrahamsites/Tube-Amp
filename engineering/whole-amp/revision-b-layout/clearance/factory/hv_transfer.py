"""Assemble a Power thermal input set from one independent ground solve and three local nets."""
import argparse
import os
import numpy as np
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from hv_source import BASE,CACHE,E,HERE,LAYOUT,REF,RESULT,SOURCE,read,sha
from hv_build import CHECK,PATCH,GEO,manifest
from hv_guard import TARGET,RECEIPT
from hv_plane import sources as ground_sources
from hv_losses import NAMES,SIGNED,RECORD,TABLE,verify as local_verify
from spread_transfer import MANIFEST,version,write

DELTA = sorted((*NAMES,"GND"))


def inputs():
    previous = read(REF/MANIFEST)
    assert previous["pcb_hash"]==BASE and previous["source_hash"]==sha(SOURCE)
    assert all(sha(REF/n)==h for n,h in previous["products"].items())
    paths = [E/n for n in previous["inputs"] if n.startswith("power-")]
    paths += [LAYOUT/"mating/factory/mesh.py",LAYOUT/"spread/factory/spread_transfer.py"]
    paths += [LAYOUT/"current"/n for n in ("adapter.py","branches.py","foil.py","ports.py",
                                         "dissipation.py","plane.py","enable.py","points.json")]
    active = {p.name:sha(p) for p in paths}
    assert all(previous["inputs"][k]==v for k,v in active.items())
    other = [CHECK,PATCH,RESULT/RECORD,RESULT/TABLE,RESULT/"inspection.json",
             *[HERE/("hv_"+k+".py") for k in ("losses","plane","guard","transfer","verify")]]
    return dict(active,spread_manifest=sha(REF/MANIFEST),**{p.name:sha(p) for p in other})


def preflight():
    stamp = inputs()
    check = read(CHECK)
    assert check["patch_sha256"]==sha(PATCH) and check["inputs"]==manifest()
    assert check["source_hash"]==BASE and not check["release"] and not check["hardware_verified"]
    prior = read(REF/MANIFEST)
    target = check["audit"]["board_hash"]
    geometry = read(GEO)
    assert geometry["pcb_hash"]==target and geometry["audit_hash"]==sha(CHECK)
    assert geometry["parts"]==read(REF/GEO.name)["parts"]
    assert version()==prior["revision"]
    local = local_verify()
    assert local["pcb_hash"]==target and local["parent"]==BASE
    survey = read(RESULT/"inspection.json")
    assert survey["geometry"]["board_hash"]==target and survey["inputs"]["checks.json"]==sha(CHECK)
    actual = survey["copper"]
    baseline = prior["copper"]["reference"]
    posted = prior["copper"]["trial"]
    assert set(actual)==set(posted)==set(baseline) and len(posted)==115
    assert sorted(k for k in posted if posted[k]!=actual[k])==survey["changed_from_spread"]==DELTA
    assert all(actual[n]==posted[n] for n in ("+5V","CTRL_RAW","+12V","B_RECT","B_SCREEN","HV_B"))
    status = dict(reference=baseline,trial=actual,changed=sorted(n for n in actual if actual[n]!=baseline[n]))
    return target,stamp,status,local


def ground_record(target):
    receipt = read(RESULT/RECEIPT)
    data = read(RESULT/TARGET)
    assert data["pcb_hash"]==receipt["board"]==target and receipt["exit"]==0
    assert receipt["plane_sha256"]==sha(RESULT/TARGET) and data["inputs"]==ground_sources()
    assert receipt["guard"]==sha(HERE/"hv_guard.py") and receipt["worker"]==sha(HERE/"hv_plane.py")
    assert data["solver_hash"]==sha(LAYOUT/"current/plane.py")
    old = read(REF/TARGET)["group"]
    row = data["group"]
    assert all(old[k]==row[k] for k in ("source","sink","grid_mm","calculation_A","full_plane"))
    assert row["grid_mm"]==.075 and row["full_plane"] and not row["warnings"] and row["residual"]<1.e-6
    assert row!=old and abs(row["omitted_fraction"])<.0005
    assert abs(row["watts"]-row["mohm"]*.001*row["calculation_A"]**2)<row["watts"]*1.e-6
    return row


def rekey(name,target,field="pcb_hash"):
    obj = read(REF/name)
    assert obj[field]==BASE
    obj.update(unchanged_rows_from=BASE)
    obj[field] = target
    return obj


def transfer(folder):
    target,stamp,status,local = preflight()
    ground = ground_record(target)
    for item in (GEO.name,TARGET):
        shutil.copyfile(RESULT/item,folder/item)
    branch = rekey("branch-changes.json",target)
    branch["groups"].update(local["groups"])
    foil = rekey("power-foil.json",target)
    foil["groups"].update(local["foil"])
    foil["groups"]["GND"] = {k:v for k,v in ground.items() if k not in ("tile_W","hole_W_by_layer")}
    foil["groups"]["GND"]["tiles_from"] = TARGET
    ports = rekey("power-ports.json",target)
    assert ports["basis_file_hash"]==sha(REF/"power-ports.npz")
    assert set(ports["groups"]) & set(DELTA)==set(SIGNED)
    ports["groups"].update(local["ports"])
    with np.load(REF/"power-ports.npz",allow_pickle=False) as old, \
         np.load(RESULT/TABLE,allow_pickle=False) as new:
        assert set(old.files)==set(ports["groups"]) and set(new.files)==set(SIGNED)
        vectors = {key:(new if key in SIGNED else old)[key] for key in old.files}
    np.savez_compressed(folder/"power-ports.npz",**vectors)
    ports["basis_file_hash"] = sha(folder/"power-ports.npz")
    enable = rekey("power-enable.json",target,"geometry_hash")
    assert enable["group"]["net"]=="CTRL_RAW" and enable["basis_hash"]==sha(REF/"power-enable.npz")
    shutil.copyfile(REF/"power-enable.npz",folder/"power-enable.npz")
    for name,data in (("power-foil.json",foil),("power-ports.json",ports),
                      ("power-enable.json",enable),("branch-changes.json",branch)):
        write(folder/name,data)
    assert stamp==inputs()
    prior = read(REF/MANIFEST)
    products = {n:sha(folder/n) for n in prior["products"]}
    data = dict(pcb_hash=target,source_hash=sha(SOURCE),revision=prior["revision"],inputs=stamp,
                copper=status,spread_source=BASE,changes_since_spread=DELTA,
                products=products,hardware_verified=False,release=False)
    write(folder/MANIFEST,data)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    options = cli.add_mutually_exclusive_group()
    options.add_argument("--record",action="store_true")
    options.add_argument("--preflight",action="store_true")
    args = cli.parse_args()
    if args.preflight:
        print("hv_transfer.py  /  input checks passed",preflight()[0])
    else:
        from hv_verify import verify
        with TemporaryDirectory(prefix="RenegadeHVPacked-",dir=CACHE) as temp:
            folder = Path(temp)
            transfer(folder)
            verify(folder)
            for name in [*read(folder/MANIFEST)["products"],MANIFEST]:
                if args.record and name not in (GEO.name,TARGET) and not (RESULT/name).exists():
                    shutil.copyfile(folder/name,RESULT/name)
                assert sha(folder/name)==sha(RESULT/name),name

