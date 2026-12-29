"""Assemble the heat reader's Main input files without changing B1 or solving again."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import numpy as np
from vent_sources import (AUDIT,BASE,CACHE,CHANGED,CHECK,CURRENT,E,GEO,HERE,LAYOUT,OUT,SMALL,
                          TARGET,pinned,read,sha,write,version)
from vent_loss import LOCAL,MAPPED,RAW,verify as verify_small
from vent_guard import PLANE,RECEIPT
from vent_plane import stamp as plane_stamp
from vent_geometry import RECORD
from branches import LEDGER

MANIFEST = "thermal-inputs.json"
CORE = ("main-geometry.json","main-audit.json",PLANE)
PRODUCTS = (*CORE,"main-foil.json","main-ports.json","main-ports.npz",
            "main-branches.json","branch-changes.json","effective-pins.json","physical-ports.json",RAW)


def inputs():
    other = [RECORD,OUT/LOCAL,OUT/MAPPED,OUT/RAW,LEDGER,
             *[HERE/("vent_"+q+".py") for q in ("sources","geometry","ports","loss","guard","plane",
                                                "transfer","verify","reader")]]
    return dict(pinned(),**{p.name:sha(p) for p in other})


def prepare():
    status = read(RECORD)
    stamp = inputs()
    assert status["inputs"]==pinned() and status["pcb_hash"]==TARGET
    assert sha(OUT/CORE[0])==sha(GEO) and sha(OUT/CORE[1])==sha(AUDIT)
    cells = status["copper"]
    orig,new = cells["reference"],cells["trial"]
    assert len(orig)==88 and set(orig)==set(new)
    assert sorted(k for k in orig if orig[k]!=new[k])==cells["changed"]==list(CHANGED)
    assert status["revision"]==version()
    info = verify_small()
    assert info["inputs"][RECORD.name]==sha(RECORD)
    assert read(E/"main-branches.json")["ledger"]==sha(LEDGER)
    assert read(E/"main-branches.json")["pins"]==sha(CURRENT/"points.json")
    return stamp,cells,info


def ground():
    plane = read(OUT/PLANE)
    run = read(OUT/RECEIPT)
    assert run["exit"]==0 and run["board"]==TARGET==plane["pcb_hash"]
    assert run["plane_sha256"]==sha(OUT/PLANE) and plane["inputs"]==plane_stamp()
    assert run["guard"]==sha(HERE/"vent_guard.py") and run["worker"]==sha(HERE/"vent_plane.py")
    assert plane["solver_hash"]==sha(CURRENT/"plane.py")
    assert run["pressure_reader"]==sha(LAYOUT/"clearance/factory/hv_guard.py")
    row = plane["group"]
    old = read(E/PLANE)["group"]
    assert row!=old and row["grid_mm"]==.075 and row["full_plane"]
    assert not row["warnings"] and row["residual"]<1.e-6 and abs(row["omitted_fraction"])<.0005
    assert all(row[k]==old[k] for k in ("source","sink","net","grid_mm","calculation_A"))
    return row


def copy_record(name):
    data = read(E/name)
    assert data["pcb_hash"]==BASE and data["revision"]==version()
    assert not data["release"] and not data["hardware_verified"]
    data.update(pcb_hash=TARGET,unchanged_rows_from=BASE)
    return data


def pack(folder):
    stamp,cells,small = prepare()
    ref = ground()
    for name in (*CORE,RAW):
        shutil.copyfile(OUT/name,folder/name)
    # Preserve the ledger and the original four branches. Add the second plate load separately.
    branches = copy_record("main-branches.json")
    branches["groups"]["B_PRE"] = small["branch"]
    names = read(CURRENT/"points.json")["main"]
    names["B_PRE"] += " R146.1"
    write(folder/"effective-pins.json",{"main":names})
    branches.update(pins=sha(folder/"effective-pins.json"),pins_file="effective-pins.json")
    write(folder/"main-branches.json",branches)
    changes = dict(pcb_hash=TARGET,source_hash=sha(E/"main-branches.json"),revision=version(),
                   groups={"B_PRE":small["branch"]},new_terminal="R146.1",release=False,hardware_verified=False)
    write(folder/"branch-changes.json",changes)
    foil = copy_record("main-foil.json")
    foil["groups"].update(small["foil"])
    foil["groups"]["GND"] = {k:v for k,v in ref.items() if k not in ("tile_W","hole_W_by_layer")}
    foil["groups"]["GND"]["tiles_from"] = PLANE
    write(folder/"main-foil.json",foil)
    ports = copy_record("main-ports.json")
    assert ports["basis_file_hash"]==sha(E/"main-ports.npz")
    assert set(ports["groups"])&set(CHANGED)=={"B_PRE"}
    ports["groups"]["B_PRE"] = small["heat_B_PRE"]
    with np.load(E/"main-ports.npz",allow_pickle=False) as old,np.load(OUT/MAPPED,allow_pickle=False) as folded:
        assert set(old.files)==set(ports["groups"])
        arrays = {k:(folded if k=="B_PRE" else old)[k] for k in old.files}
    np.savez_compressed(folder/"main-ports.npz",**arrays)
    ports["basis_file_hash"] = sha(folder/"main-ports.npz")
    ports["aggregate_input"] = "B_PRE first load is total R21 and R146 current. Second load is total R22 and R145 current."
    write(folder/"main-ports.json",ports)
    explicit = {k:ports[k] for k in ("tag","pcb_hash","revision","reader_hash","code_hash","tile_mm",
                                      "hardware_verified","release")}
    explicit.update(groups=small["physical"],basis_file_hash=sha(folder/RAW),projection=small["projection"],
                    notes=small["notes"])
    write(folder/"physical-ports.json",explicit)
    assert inputs()==stamp
    meta = dict(tag="main",pcb_hash=TARGET,source_hash=BASE,revision=version(),inputs=stamp,copper=cells,
        changes_since_B1=list(CHANGED),products={n:sha(folder/n) for n in PRODUCTS},
        heat_files=["main-geometry.json","main-audit.json","main-ports.json","main-ports.npz",
                    "main-foil.json",PLANE],optional_files=["physical-ports.json",RAW],
        hardware_verified=False,release=False)
    write(folder/MANIFEST,meta)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--preflight",action="store_true")
    flags.add_argument("--record",action="store_true")
    args = parser.parse_args()
    if args.preflight:
        print("vent_transfer.py  /  preflight",prepare()[1]["changed"])
    else:
        from vent_verify import verify
        with TemporaryDirectory(dir=CACHE,prefix="MainVentTransfer-") as scratch:
            folder = Path(scratch)
            pack(folder)
            verify(folder)
            for name in (*PRODUCTS,MANIFEST):
                if args.record and not (OUT/name).exists():
                    shutil.copyfile(folder/name,OUT/name)
                assert sha(folder/name)==sha(OUT/name),name
        print("vent_transfer.py  /  thermal manifest",sha(OUT/MANIFEST))

