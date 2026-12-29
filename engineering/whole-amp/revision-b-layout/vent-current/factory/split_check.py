"""Independently verify signed physical maps and the single-load DR_P3 heat reduction."""
from itertools import combinations
import argparse
from pathlib import Path
import numpy as np
from wide_sources import BASE,CENTER,E,FIRST,HERE,OUT,TARGET,read,sha,write
from vent_ports import validate

FILE = "split-check.json"


def check_group(q,array):
    validate(q,array)
    units = np.eye(len(q["sinks"]))
    trials = list(units)
    for x,y in combinations(units,2):
        trials.extend((x+y,x-y))
    matrix = np.asarray(q["terminal_ohm"])
    worst = 0.
    for x in trials:
        terms = np.array([x[i]*x[j] for i,j in q["elements"]])
        losses = array[:,4:]@terms
        assert losses.min()>=-1.e-12
        total = float(x@matrix@x)
        error = abs(float(np.sum(losses))-total)
        assert error<max(1.e-9,.00003*matrix.max())
        worst = max(worst,error)
    return dict(signed_cases=len(trials),maximum_error_W=worst)


def fold(q,array):
    assert q["anchor"]=="J1003.1" and q["sinks"]==["R21.2","R146.2"]
    assert q["elements"]==[[0,0],[0,1],[1,1]] and array.shape==(72,7)
    matrix = np.asarray(q["terminal_ohm"])
    effective = float(np.sum(matrix)*.25)
    tiles = .25*array[:,4:].sum(axis=1)
    assert tiles.min()>=-1.e-12 and abs(float(tiles.sum())-effective)<1.e-9
    worst = 0.
    for i in (0.,.001,-.001,1.,-1.):
        x = np.full(2,.5*i)
        original = array[:,4:]@np.array([x[a]*x[b] for a,b in q["elements"]])
        worst = max(worst,float(np.max(np.abs(original-tiles*i*i))))
    assert worst<1.e-12
    return dict(net=q["net"],anchor=q["anchor"],sinks=q["sinks"],elements=q["elements"],
        rows=q["rows"],weights=[.25,.25,.25],equivalent_ohm=effective,integrated_ohm=float(tiles.sum()),
        check_A=[0.,.001,-.001,1.,-1.],maximum_tile_error_W=worst,
        single_load_rule="Replace single DR_P3. Keep first four columns. Multiply each remaining column by 0.25 and sum.",
        contribution_nW_at_1mA=1000*effective)


def check(folder,record):
    info = read(folder/"thermal-inputs.json")
    board = FIRST if folder==CENTER else TARGET
    assert info["pcb_hash"]==board and info["source_hash"]==BASE
    assert all(sha(folder/name)==value for name,value in info["products"].items())
    data = read(folder/"physical-ports.json")
    assert data["basis_file_hash"]==sha(folder/"physical-ports.npz")
    with np.load(folder/"physical-ports.npz",allow_pickle=False) as table:
        assert set(data["groups"])==set(table.files)
        signed = {k:check_group(v,table[k]) for k,v in data["groups"].items()}
        out = fold(data["groups"]["DR_P3"],table["DR_P3"])
    result = dict(pcb_hash=board,source_hash=BASE,manifest_sha256=sha(folder/"thermal-inputs.json"),
        checker_sha256=sha(Path(__file__)),DR_P3=out,physical=signed,release=False,hardware_verified=False)
    if record and not (folder/FILE).exists():
        write(folder/FILE,result)
    assert read(folder/FILE)==result
    print("split_check.py  /",folder.name,sum(t["signed_cases"] for t in signed.values()),"signed physical tests",out)
    return out


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    assert check(CENTER,args.record)==check(OUT,args.record)
