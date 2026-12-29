"""Recompute three changed supply models only. A ground remap is still required."""
import os
for variable in ("OPENBLAS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","OMP_NUM_THREADS",
                 "MKL_NUM_THREADS","NUMEXPR_MAX_THREADS"):
    os.environ[variable] = "1"
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import numpy as np

from hv_source import REF,BASE,E,RESULT,LAYOUT,read,sha
from hv_build import CACHE,CHECK,build
from spread_transfer import update,foil_row,changed_ports,load_board,finish,version,digest
from hv_inspect import parser

NAMES = ("HV_A","B_RAW","B_PRE")
SIGNED = ("B_RAW","B_PRE")
RECORD = "local-losses.json"
TABLE = "local-ports.npz"


def originals():
    prior = read(REF/"branch-changes.json")["groups"]
    raw = read(E/"power-branches.json")["groups"]
    return {k:(prior if k in prior else raw)[k] for k in NAMES}


def source_records():
    files = [CHECK,RESULT/"inspection.json",REF/"thermal-inputs.json",REF/"branch-changes.json",
             E/"power-branches.json",REF/"power-ports.json",REF/"power-foil.json",
             LAYOUT/"spread/factory/spread_transfer.py",LAYOUT/"mating/factory/mesh.py",
             *[LAYOUT/"current"/(f+".py") for f in ("adapter","branches","ports","foil","dissipation")]]
    return {str(f.relative_to(LAYOUT)):sha(f) for f in files}


def solve_segments(path,folder):
    assert path.resolve().is_relative_to(CACHE.resolve())
    record = read(RESULT/"inspection.json")
    status = source_records()
    assert record["geometry"]["board_hash"]==sha(path)==read(CHECK)["audit"]["board_hash"]
    assert sorted((*NAMES,"GND"))==record["changed_from_spread"]
    assert read(REF/"thermal-inputs.json")["revision"]==version()
    board = load_board(path)
    assert digest(board)==record["copper"]
    model = finish(board)
    previous = originals()
    foil = read(REF/"power-foil.json")
    ports = read(REF/"power-ports.json")
    rows = {}
    single = {}
    for n in NAMES:
        rows[n] = update(board,model,n,previous[n])
        single[n] = foil_row(model,n,foil,rows[n])
    bases = changed_ports(model,ports,SIGNED)
    np.savez_compressed(folder/TABLE,**bases)
    assert status==source_records()
    result = dict(pcb_hash=sha(path), parent=BASE, inputs=status, revision=version(),
                  groups=rows, foil=single, ports={n:ports["groups"][n] for n in SIGNED},
                  local_basis=sha(folder/TABLE), requires_new_ground=True, release=False,hardware_verified=False)
    (folder/RECORD).write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")


def verify(folder=RESULT):
    data = read(folder/RECORD)
    assert data["inputs"]==source_records() and data["local_basis"]==sha(folder/TABLE)
    assert data["pcb_hash"]==read(CHECK)["audit"]["board_hash"]
    previous = originals()
    prior_foil = read(REF/"power-foil.json")["groups"]
    prior_ports = read(REF/"power-ports.json")["groups"]
    for name,group in data["groups"].items():
        earlier = previous[name]
        assert group["within_copper_budget"]
        assert [(x["source"],x["sink"]) for x in earlier["paths"]]==[
            (x["source"],x["sink"]) for x in group["paths"]]
        row = data["foil"][name]
        assert all(row[k]==prior_foil[name][k] for k in ("source","sink","grid_mm","calculation_A"))
        assert row["residual"]<1.e-6 and not row["warnings"]
        integrated = sum(t[-1] for t in row["tile_W"]+row["hole_W_by_layer"])
        assert abs(row["watts"]-integrated)<max(1.e-13,row["watts"]*.00051)
    with np.load(folder/TABLE,allow_pickle=False) as power:
        assert set(power.files)==set(SIGNED)
        for n,row in data["ports"].items():
            assert all(row[k]==prior_ports[n][k] for k in ("anchor","sinks","grid_mm","elements"))
            assert row["residual"]<1.e-6
            coefficients = power[n]
            assert coefficients.shape==(row["rows"],4+len(row["elements"]))
            a = np.array(row["terminal_ohm"])
            sums = np.array([a[i,j] if i==j else a[i,j]+a[j,i] for i,j in row["elements"]])
            assert np.max(np.abs(sums-coefficients[:,4:].sum(axis=0)))<max(1.e-9,3.e-5*a.max())
    return data


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--candidate",type=Path)
    cli.add_argument("--record",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    if not args.check:
        with TemporaryDirectory(prefix="RenegadeLocalHV-",dir=CACHE) as tmp:
            folder = Path(tmp)
            acquire = nullcontext((args.candidate,None)) if args.candidate else build(False)
            with acquire as (path,_):
                solve_segments(path,folder)
            verify(folder)
            for name in (RECORD,TABLE):
                if args.record:
                    shutil.copyfile(folder/name,RESULT/name)
                assert sha(folder/name)==sha(RESULT/name)
    data = verify()
    print(sum(len(g["paths"]) for g in data["groups"].values()),"local path pairs verified")

