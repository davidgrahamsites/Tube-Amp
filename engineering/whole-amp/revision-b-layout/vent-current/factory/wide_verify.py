"""Validate both deltas, the signed responses and the actual thermal reader."""
from pathlib import Path
import subprocess
import sys
import numpy as np
from wide_sources import (BASE,CENTER,CHANGED,DELTA,E,FIRST,GEO,HERE,OUT,SMALL,TARGET,read,sha,version)
from wide_transfer import MANIFEST,MAPPED,NET,PLANE,PRODUCTS,RAW,ground,prepare
from vent_ports import validate


def check_branches(folder,small):
    before = read(CENTER/"main-branches.json")
    data = read(folder/"main-branches.json")
    assert before["ledger"]==data["ledger"] and len(data["groups"])==9
    assert sha(folder/data["pins_file"])==data["pins"]==before["pins"]
    pts = read(folder/data["pins_file"])["main"]
    assert set(pts)==set(before["groups"])==set(data["groups"])
    updates = read(folder/"branch-changes.json")["groups"]
    assert set(updates)=={NET,"B_PRE"}
    for net,row in data["groups"].items():
        if net in updates:
            assert updates[net]==row
        if net!=NET:
            assert before["groups"][net]==row
            continue
        assert small["branch"]==row and row["within_copper_budget"] and row["worst_mohm"]<row["budget_mohm"]
        assert row["worst_mohm"]==max(p["reduced"]["mohm"] for p in row["paths"])
        src,*sinks = pts[net].split()
        assert [(r["source"],r["sink"]) for r in row["paths"]]==[(src,s) for s in sinks]
        for p in row["paths"]:
            for key in ("nominal","reduced"):
                result = p[key]
                assert result["residual"]<1.e-6 and not result["warnings"]
                assert abs(result["mW"]-result["integral_mW"])<max(1.e-8,result["mW"]*1.e-5)


def check_rows(folder,small):
    control = read(E/"main-foil.json")["groups"]
    prior = read(CENTER/"main-foil.json")["groups"]
    new = read(folder/"main-foil.json")["groups"]
    assert len(new)==88 and set(new)==set(prior)==set(control)
    ref = ground()
    summary = {k:v for k,v in ref.items() if k not in ("tile_W","hole_W_by_layer")}
    assert new["GND"]==dict(summary,tiles_from=PLANE) and sha(folder/PLANE)==sha(OUT/PLANE)
    new["GND"] = ref
    prior["GND"] = read(CENTER/PLANE)["group"]
    for name,row in new.items():
        old = prior[name]
        assert all(row[k]==old[k] for k in ("source","sink","net","method","allocated","grid_mm","calculation_A"))
        if name not in CHANGED:
            assert control[name]==row
        if name not in DELTA:
            assert old==row
        elif name!="GND":
            assert row==small["foil"][name]
        assert row["watts"]>=0 and row["residual"]<1.e-6 and not row["warnings"]
        integrated = sum(q[-1] for q in row["tile_W"]+row["hole_W_by_layer"])
        assert abs(integrated-row["watts"])<max(.00051*row["watts"],1.e-13)
        assert abs(row["watts"]-row["mohm"]*.001*row["calculation_A"]**2)<max(1.e-12,row["watts"]*1.e-6)
    return len(new)


def check_ports(folder,small):
    prior = read(CENTER/"main-ports.json")
    data = read(folder/"main-ports.json")
    extra = read(folder/"physical-ports.json")
    assert extra["groups"]==small["physical"] and extra["projection"]==read(CENTER/"physical-ports.json")["projection"]
    assert data["basis_file_hash"]==sha(folder/"main-ports.npz")
    assert extra["basis_file_hash"]==sha(folder/RAW)==small["physical_file_hash"]
    assert prior["basis_file_hash"]==sha(CENTER/"main-ports.npz")
    count = 0
    with np.load(CENTER/"main-ports.npz",allow_pickle=False) as old, \
         np.load(folder/"main-ports.npz",allow_pickle=False) as new, \
         np.load(folder/RAW,allow_pickle=False) as raw, \
         np.load(OUT/MAPPED,allow_pickle=False) as solved:
        groups = data["groups"]
        assert len(groups)==7 and set(groups)==set(prior["groups"])==set(old.files)==set(new.files)
        assert set(raw.files)==set(CHANGED)-{"GND"}
        for name in raw.files:
            validate(extra["groups"][name],raw[name])
        for name,row in groups.items():
            old_row = prior["groups"][name]
            assert all(row[k]==old_row[k] for k in ("anchor","sinks","grid_mm","elements"))
            if name==NET:
                assert row==small["heat_COIL_CH"] and np.array_equal(new[name],solved[name])
            else:
                assert row==old_row and np.array_equal(new[name],old[name])
            validate(row,new[name])
            count += len(row["elements"])
    return len(groups),count


def verify(folder=OUT):
    stamp,status,small = prepare()
    record = read(folder/MANIFEST)
    assert record["source_hash"]==BASE and record["prior_hash"]==FIRST and record["pcb_hash"]==TARGET
    assert record["revision"]==version() and not record["release"] and not record["hardware_verified"]
    assert record["inputs"]==stamp and record["copper"]==status
    assert record["changes_since_B1"]==list(CHANGED) and record["changes_since_vent"]==list(DELTA)
    assert set(record["products"])==set(PRODUCTS)
    assert all(sha(folder/name)==value for name,value in record["products"].items())
    assert sha(folder/"main-geometry.json")==sha(GEO)
    assert read(folder/"main-geometry.json")["audit_hash"]==sha(folder/"main-audit.json")
    for name in PRODUCTS:
        if name.endswith(".json") and name!="effective-pins.json":
            rec = read(folder/name)
            assert rec["pcb_hash"]==TARGET and not rec["release"] and not rec["hardware_verified"]
    check_branches(folder,small)
    n = check_rows(folder,small)
    p,m = check_ports(folder,small)
    assert n==88 and p==7 and m==35 and n-p+m==116
    subprocess.run([sys.executable,"-B",str(HERE/"vent_reader.py"),str(folder)],check=True)
    print("wide_verify.py  /  88 Main paths, 7 heat port sets, 116 heat coefficients, 12 physical bases",flush=True)


if __name__=="__main__":
    verify()
