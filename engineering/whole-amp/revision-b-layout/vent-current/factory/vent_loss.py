"""Recompute seven small Main nets. This module cannot start a plane solve."""
import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import numpy as np
from vent_sources import (BASE,CACHE,E,GEO,HERE,OUT,SMALL,TARGET,candidate,digest,finish,
                          load_trial,pinned,read,sha,version,write)
from vent_geometry import RECORD
from vent_ports import nominal,physical,validate
from foil import analyze,runs
from branches import solve

LOCAL = "small-nets.json"
RAW = "physical-ports.npz"
MAPPED = "heat-input.npz"


def inputs():
    files = [RECORD,*[HERE/("vent_"+n+".py") for n in ("sources","geometry","ports","loss")]]
    return {f.name:sha(f) for f in files}


def branch(board,fine):
    base = read(E/"main-branches.json")["groups"]["B_PRE"]
    rows = []
    endpoints = [[r["source"],r["sink"]] for r in base["paths"]]+[["J1007.2","R146.1"]]
    assert min(t.width for t in fine.tracks if t.net=="B_PRE")>=3*base["cell_mm"]
    for source,sink in endpoints:
        row = dict(source=source,sink=sink)
        for label,b,wall in (("nominal",board,20),("reduced",fine,15)):
            trial = solve(b,"B_PRE",[source],[sink],base["amp"],base["cell_mm"],wall)
            assert not trial["warnings"] and trial["residual"]<1.e-6
            row[label] = trial
        print("vent_loss.py  /  B_PRE",sink,round(row["reduced"]["mohm"],5),"mΩ",flush=True)
        rows.append(row)
    peak = max(row["reduced"]["mohm"] for row in rows)
    return dict(base,paths=rows,worst_mohm=peak,within_copper_budget=peak<base["budget_mohm"])


def run(path,temp):
    stamp = inputs()
    pcb = load_trial(path)
    copper = read(RECORD)
    assert digest(pcb)==copper["copper"]["trial"] and copper["inputs"]==pinned()
    thin = finish(pcb)
    prior = read(E/"main-branches.json")
    original = read(E/"main-foil.json")
    assert prior["pcb_hash"]==original["pcb_hash"]==BASE
    changed = branch(pcb,thin)
    specs = dict(prior["groups"],B_PRE=changed)
    old = {q[0]:q for q in runs("main",read(E/"main-geometry.json"),prior["groups"],.2)}
    new = {q[0]:q for q in runs("main",read(GEO),specs,.2)}
    assert set(old)==set(new)==set(original["groups"])
    assert all(old[k]==new[k] for k in old if k not in SMALL)
    assert [n for n in new if old[n][1:3]!=new[n][1:3]]==["DR_P3"]
    foil = {}
    for net in SMALL:
        job = new[net]
        assert min(t.width for t in thin.tracks if t.net==net)>=3*job[5]
        foil[net] = analyze("main",thin,job)
        print("vent_loss.py  /  probe",net,job[1:3],round(foil[net]["mohm"],5),"mΩ",flush=True)
    matched = analyze("main",thin,old["DR_P3"])
    groups,bases = physical(thin)
    reduced,projected,tests = nominal(groups["B_PRE"],bases["B_PRE"])
    np.savez_compressed(temp/RAW,**bases)
    np.savez_compressed(temp/MAPPED,B_PRE=projected)
    data = dict(pcb_hash=TARGET,source_hash=BASE,revision=version(),inputs=stamp,
        branch=changed,foil=foil,prior_pair_DR_P3=matched,physical=groups,heat_B_PRE=reduced,projection=tests,
        physical_file_hash=sha(temp/RAW),heat_file_hash=sha(temp/MAPPED),
        notes=["Physical bases are alternatives. Do not add them to assigned coefficients.",
               "Only B_PRE has a current budget among changed networks. The other six are probes.",
               "Main ground must be recalculated independently."],release=False,hardware_verified=False)
    assert inputs()==stamp and pinned()==copper["inputs"]
    write(temp/LOCAL,data)


def verify(folder=OUT):
    data = read(folder/LOCAL)
    assert data["inputs"]==inputs() and data["pcb_hash"]==TARGET and data["source_hash"]==BASE
    assert data["physical_file_hash"]==sha(folder/RAW) and data["heat_file_hash"]==sha(folder/MAPPED)
    assert data["branch"]["within_copper_budget"] and len(data["branch"]["paths"])==5
    assert set(data["foil"])==set(SMALL)
    for row in [*data["foil"].values(),data["prior_pair_DR_P3"]]:
        total = sum(t[-1] for t in row["tile_W"]+row["hole_W_by_layer"])
        assert row["residual"]<1.e-6 and not row["warnings"]
        assert abs(total-row["watts"])<max(1.e-12,1.e-6*row["watts"])
    with np.load(folder/RAW,allow_pickle=False) as raw,np.load(folder/MAPPED,allow_pickle=False) as folded:
        assert set(raw.files)==set(SMALL) and folded.files==["B_PRE"]
        for name,group in data["physical"].items():
            validate(group,raw[name])
        rec,table,tests = nominal(data["physical"]["B_PRE"],raw["B_PRE"])
        assert json.loads(json.dumps(rec))==data["heat_B_PRE"] and tests==data["projection"]
        assert np.array_equal(table,folded["B_PRE"])
    return data


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate",type=Path)
    parser.add_argument("--record",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    if not args.check:
        with TemporaryDirectory(dir=CACHE,prefix="MainVentSmall-") as tmp:
            folder = Path(tmp)
            with candidate(args.candidate) as path:
                run(path,folder)
            verify(folder)
            for name in (LOCAL,RAW,MAPPED):
                if args.record and not (OUT/name).exists():
                    shutil.copyfile(folder/name,OUT/name)
                assert sha(OUT/name)==sha(folder/name)
    print("vent_loss.py  /  seven net checks passed",verify()["projection"])

