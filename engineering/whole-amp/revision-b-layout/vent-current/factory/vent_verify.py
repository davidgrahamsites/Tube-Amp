"""Gate all reused and changed Main thermal inputs. No network solution here."""
import subprocess
import sys
from pathlib import Path
import numpy as np
from vent_sources import BASE,CHANGED,E,GEO,HERE,OUT,SMALL,TARGET,read,sha,version
from vent_transfer import MANIFEST,MAPPED,PLANE,PRODUCTS,RAW,ground,prepare
from vent_ports import validate


def check_branches(folder,small):
    old = read(E/"main-branches.json")
    new = read(folder/"main-branches.json")
    assert old["ledger"]==new["ledger"] and len(new["groups"])==9
    assert sha(folder/new["pins_file"])==new["pins"]
    points = read(folder/new["pins_file"])["main"]
    assert set(points)==set(new["groups"])==set(old["groups"])
    for net,row in new["groups"].items():
        if net=="B_PRE":
            assert row==small["branch"]==read(folder/"branch-changes.json")["groups"][net]
            assert row["within_copper_budget"] and row["worst_mohm"]<row["budget_mohm"]
            assert row["worst_mohm"]==max(p["reduced"]["mohm"] for p in row["paths"])
            for p in row["paths"]:
                for which in ("nominal","reduced"):
                    result = p[which]
                    assert result["residual"]<1.e-6 and not result["warnings"]
                    assert abs(result["mW"]-result["integral_mW"])<max(1.e-8,result["mW"]*1.e-5)
        else:
            assert row==old["groups"][net]
        src,*sinks = points[net].split()
        assert [(r["source"],r["sink"]) for r in row["paths"]]==[(src,s) for s in sinks]


def check_rows(folder,small):
    orig = read(E/"main-foil.json")["groups"]
    new = read(folder/"main-foil.json")["groups"]
    assert len(new)==88 and set(new)==set(orig)
    ref = ground()
    summary = {k:v for k,v in ref.items() if k not in ("tile_W","hole_W_by_layer")}
    assert new["GND"]==dict(summary,tiles_from=PLANE) and sha(folder/PLANE)==sha(OUT/PLANE)
    new["GND"] = ref
    orig["GND"] = read(E/PLANE)["group"]
    for name,row in new.items():
        old = orig[name]
        assert all(row[k]==old[k] for k in ("net","method","allocated","grid_mm","calculation_A"))
        if name!="DR_P3":
            assert old["source"]==row["source"] and old["sink"]==row["sink"]
        else:
            assert row["source"]==old["source"]=="J1003.1"
            assert row["sink"]=="R146.2" and old["sink"]==small["prior_pair_DR_P3"]["sink"]=="R21.2"
        if name not in CHANGED:
            assert old==row
        elif name!="GND":
            assert row==small["foil"][name]
        assert row["watts"]>=0 and row["residual"]<1.e-6 and not row["warnings"]
        integrated = sum(q[-1] for q in row["tile_W"]+row["hole_W_by_layer"])
        assert abs(integrated-row["watts"])<max(.00051*row["watts"],1.e-13)
        assert abs(row["watts"]-row["mohm"]*.001*row["calculation_A"]**2)<max(1.e-12,row["watts"]*1.e-6)
    return len(new)


def check_ports(folder,small):
    source = read(E/"main-ports.json")
    reduced = read(folder/"main-ports.json")
    physical = read(folder/"physical-ports.json")
    assert physical["groups"]==small["physical"] and physical["projection"]==small["projection"]
    assert reduced["basis_file_hash"]==sha(folder/"main-ports.npz")
    assert physical["basis_file_hash"]==sha(folder/RAW)==small["physical_file_hash"]
    assert source["basis_file_hash"]==sha(E/"main-ports.npz")
    count = 0
    with np.load(E/"main-ports.npz",allow_pickle=False) as old, \
         np.load(folder/"main-ports.npz",allow_pickle=False) as new, \
         np.load(folder/RAW,allow_pickle=False) as extra, \
         np.load(OUT/MAPPED,allow_pickle=False) as folded:
        groups = reduced["groups"]
        assert len(groups)==7 and set(groups)==set(source["groups"])==set(old.files)==set(new.files)
        assert set(extra.files)==set(SMALL)
        for name in extra.files:
            validate(physical["groups"][name],extra[name])
        for name,row in groups.items():
            prior = source["groups"][name]
            assert all(row[k]==prior[k] for k in ("anchor","sinks","grid_mm","elements"))
            if name=="B_PRE":
                assert row==small["heat_B_PRE"] and np.array_equal(new[name],folded[name])
            else:
                assert row==prior and np.array_equal(new[name],old[name])
            validate(row,new[name])
            count += len(row["elements"])
    return len(groups),count


def verify(folder=OUT):
    stamp,status,small = prepare()
    record = read(folder/MANIFEST)
    assert record["source_hash"]==BASE and record["pcb_hash"]==TARGET and record["revision"]==version()
    assert record["inputs"]==stamp and record["copper"]==status and not record["release"]
    assert set(record["products"])==set(PRODUCTS)
    assert all(sha(folder/name)==value for name,value in record["products"].items())
    assert sha(folder/"main-geometry.json")==sha(GEO)
    assert read(folder/"main-geometry.json")["audit_hash"]==sha(folder/"main-audit.json")
    for name in PRODUCTS:
        if name.endswith(".json") and name!="effective-pins.json":
            assert read(folder/name)["pcb_hash"]==TARGET,name
    check_branches(folder,small)
    n = check_rows(folder,small)
    p,m = check_ports(folder,small)
    assert n==88 and p==7 and m==35 and n-p+m==116
    subprocess.run([sys.executable,"-B",str(HERE/"vent_reader.py"),str(folder)],check=True)
    print("vent_verify.py  /  88 Main paths, 7 heat port sets, 116 heat coefficients, 7 physical bases",flush=True)


if __name__=="__main__":
    verify()

