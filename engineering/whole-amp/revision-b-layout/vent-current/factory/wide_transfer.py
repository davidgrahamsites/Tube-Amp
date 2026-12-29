"""Build a separate wide-relief thermal interface from validated, matching copper."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import numpy as np
from wide_sources import (AUDIT,BASE,CACHE,CENTER,CHANGED,CURRENT,DELTA,E,FIRST,GEO,HERE,LAYOUT,
    OUT,RECORD,TARGET,pinned,read,sha,version,write)
from wide_loss import LOCAL,MAPPED,NET,RAW,verify as verify_small
from wide_guard import PLANE,RECEIPT
from wide_plane import stamp as plane_stamp
from vent_transfer import CORE,MANIFEST,PRODUCTS
from branches import LEDGER


def inputs():
    deps = [RECORD,OUT/LOCAL,OUT/MAPPED,OUT/RAW,LEDGER,HERE/"vent_reader.py",HERE/"vent_transfer.py",
             *[HERE/("wide_"+q+".py") for q in ("sources","geometry","loss","guard","plane","transfer","verify")]]
    return dict(pinned(),**{f.name:sha(f) for f in deps})


def prepare():
    state = read(RECORD)
    stamp = inputs()
    assert state["inputs"]==pinned() and state["pcb_hash"]==TARGET and state["prior_hash"]==FIRST
    assert sha(OUT/CORE[0])==sha(GEO) and sha(OUT/CORE[1])==sha(AUDIT)
    item = state["copper"]
    older,prior,new = item["reference"],state["centered"]["trial"],item["trial"]
    assert len(older)==88 and set(older)==set(prior)==set(new)
    control = read(CENTER/"copper.json")["copper"]
    assert control["reference"]==older and control["trial"]==prior
    assert sorted(n for n in older if older[n]!=new[n])==item["changed"]==list(CHANGED)
    assert sorted(n for n in prior if prior[n]!=new[n])==state["centered"]["changed"]==list(DELTA)
    assert state["revision"]==version() and read(E/"main-branches.json")["ledger"]==sha(LEDGER)
    assert read(E/"main-branches.json")["pins"]==sha(CURRENT/"points.json")
    return stamp,item,verify_small()


def ground():
    plane = read(OUT/PLANE)
    run = read(OUT/RECEIPT)
    assert run["exit"]==0 and run["board"]==TARGET==plane["pcb_hash"]
    assert run["plane_sha256"]==sha(OUT/PLANE) and plane["inputs"]==plane_stamp()
    assert run["guard"]==sha(HERE/"wide_guard.py") and run["worker"]==sha(HERE/"wide_plane.py")
    assert plane["solver_hash"]==sha(CURRENT/"plane.py")
    assert run["pressure_reader"]==sha(LAYOUT/"clearance/factory/hv_guard.py")
    row = plane["group"]
    assert row["grid_mm"]==.075 and row["full_plane"] and not row["warnings"]
    assert row["residual"]<1.e-6 and abs(row["omitted_fraction"])<.0005
    for control in (E,CENTER):
        old = read(control/PLANE)["group"]
        assert row!=old and all(row[k]==old[k] for k in ("source","sink","net","grid_mm","calculation_A"))
    return row


def copy_record(name):
    data = read(CENTER/name)
    assert data["pcb_hash"]==FIRST and data["revision"]==version()
    assert not data["release"] and not data["hardware_verified"]
    data["pcb_hash"] = TARGET
    if "unchanged_rows_from" in data:
        data["unchanged_rows_from"] = FIRST
    return data


def pack(folder):
    stamp,cells,small = prepare()
    ref = ground()
    for name in (*CORE,RAW):
        shutil.copyfile(OUT/name,folder/name)
    shutil.copyfile(CENTER/"effective-pins.json",folder/"effective-pins.json")
    for name in ("main-branches.json","branch-changes.json"):
        data = copy_record(name)
        data["groups"][NET] = small["branch"]
        write(folder/name,data)
    foil = copy_record("main-foil.json")
    foil["groups"].update(small["foil"])
    foil["groups"]["GND"] = {k:v for k,v in ref.items() if k not in ("tile_W","hole_W_by_layer")}
    foil["groups"]["GND"]["tiles_from"] = PLANE
    write(folder/"main-foil.json",foil)
    ports = copy_record("main-ports.json")
    assert ports["basis_file_hash"]==sha(CENTER/"main-ports.npz")
    assert set(ports["groups"])&set(DELTA)=={NET}
    ports["groups"][NET] = small["heat_COIL_CH"]
    with np.load(CENTER/"main-ports.npz",allow_pickle=False) as old,np.load(OUT/MAPPED,allow_pickle=False) as updated:
        assert set(old.files)==set(ports["groups"])
        arrays = {k:(updated if k==NET else old)[k] for k in old.files}
    np.savez_compressed(folder/"main-ports.npz",**arrays)
    ports["basis_file_hash"] = sha(folder/"main-ports.npz")
    write(folder/"main-ports.json",ports)
    extra = copy_record("physical-ports.json")
    extra.update(groups=small["physical"],basis_file_hash=sha(folder/RAW),notes=small["notes"])
    write(folder/"physical-ports.json",extra)
    assert inputs()==stamp
    prior = read(CENTER/MANIFEST)
    meta = dict(tag="main",pcb_hash=TARGET,source_hash=BASE,prior_hash=FIRST,revision=version(),inputs=stamp,copper=cells,
        changes_since_B1=list(CHANGED),changes_since_vent=list(DELTA),products={n:sha(folder/n) for n in PRODUCTS},
        heat_files=prior["heat_files"],optional_files=prior["optional_files"],hardware_verified=False,release=False)
    write(folder/MANIFEST,meta)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--preflight",action="store_true")
    flags.add_argument("--record",action="store_true")
    args = parser.parse_args()
    if args.preflight:
        print("wide_transfer.py  /  preflight",prepare()[1]["changed"])
    else:
        from wide_verify import verify
        with TemporaryDirectory(dir=CACHE,prefix="MainWideTransfer-") as scratch:
            folder = Path(scratch)
            pack(folder)
            verify(folder)
            for name in (*PRODUCTS,MANIFEST):
                if args.record and not (OUT/name).exists():
                    shutil.copyfile(folder/name,OUT/name)
                assert sha(folder/name)==sha(OUT/name),name
        print("wide_transfer.py  /  thermal manifest",sha(OUT/MANIFEST))
