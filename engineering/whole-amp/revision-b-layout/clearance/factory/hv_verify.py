"""Verify thermal provenance, all branch endpoints, and integrated I²R without replaying a solve."""
import numpy as np
from hv_source import BASE,REF,RESULT,SOURCE,read,sha
from hv_build import CHECK,GEO
from hv_losses import SIGNED,TABLE,originals
from hv_transfer import DELTA,MANIFEST,TARGET,preflight,ground_record


def paths(stage,local,target):
    before = read(REF/"power-foil.json")["groups"]
    actual = read(stage/"power-foil.json")["groups"]
    assert set(before)==set(actual) and len(before)==119
    before["GND"] = read(REF/TARGET)["group"]
    ground = ground_record(target)
    summary = {k:v for k,v in ground.items() if k not in ("tile_W","hole_W_by_layer")}
    assert actual["GND"]==dict(summary,tiles_from=TARGET)
    actual["GND"] = ground
    for name,row in actual.items():
        old = before[name]
        assert all(old[k]==row[k] for k in ("net","source","sink","calculation_A","grid_mm"))
        if row["net"] not in DELTA:
            assert old==row
        elif name!="GND":
            assert row==local["foil"][name]
        assert row["watts"]>=0 and row["residual"]<1.e-6 and not row["warnings"]
        watts = sum(x[-1] for x in row["tile_W"]+row["hole_W_by_layer"])
        assert abs(watts-row["watts"])<max(1.e-13,.00051*row["watts"])
    return len(actual)


def ports(stage,local):
    prior = read(REF/"power-ports.json")["groups"]
    file = read(stage/"power-ports.json")
    ports = file["groups"]
    assert file["basis_file_hash"]==sha(stage/"power-ports.npz") and len(prior)==18
    count = 0
    with np.load(stage/"power-ports.npz",allow_pickle=False) as basis, \
         np.load(REF/"power-ports.npz",allow_pickle=False) as old, \
         np.load(RESULT/TABLE,allow_pickle=False) as new:
        assert set(basis.files)==set(old.files)==set(ports)==set(prior)
        for name,group in ports.items():
            assert all(group[k]==prior[name][k] for k in ("anchor","sinks","elements","grid_mm"))
            rows = basis[name]
            if name in SIGNED:
                assert group==local["ports"][name] and np.array_equal(rows,new[name])
            else:
                assert group==prior[name] and np.array_equal(rows,old[name])
            assert np.isfinite(rows).all() and group["residual"]<1.e-6
            assert rows.shape==(group["rows"],4+len(group["elements"]))
            matrix = np.array(group["terminal_ohm"])
            sums = np.array([matrix[i,j] if i==j else matrix[i,j]+matrix[j,i] for i,j in group["elements"]])
            assert np.max(np.abs(sums-rows[:,4:].sum(axis=0)))<max(1.e-9,3.e-5*matrix.max())
            count += len(sums)
    return count


def verify(stage=RESULT):
    target,stamp,status,local = preflight()
    record = read(stage/MANIFEST)
    assert record["inputs"]==stamp and record["source_hash"]==sha(SOURCE)
    assert record["spread_source"]==BASE and record["changes_since_spread"]==DELTA
    assert record["pcb_hash"]==target and record["copper"]==status
    assert all(sha(stage/n)==v for n,v in record["products"].items())
    assert read(CHECK)["erc_drc"]==read(REF/"checks.json")["erc_drc"]
    assert sha(stage/GEO.name)==sha(GEO) and sha(stage/TARGET)==sha(RESULT/TARGET)
    assert not record["release"] and not record["hardware_verified"]
    for name in ("power-foil.json","power-ports.json",TARGET,GEO.name,"branch-changes.json"):
        assert read(stage/name)["pcb_hash"]==target
    enable = read(stage/"power-enable.json")
    assert enable["geometry_hash"]==target and enable["group"]==read(REF/"power-enable.json")["group"]
    assert sha(stage/"power-enable.npz")==sha(REF/"power-enable.npz")==enable["basis_hash"]
    assert paths(stage,local,target)+ports(stage,local)==230
    changes = read(stage/"branch-changes.json")["groups"]
    earlier = read(REF/"branch-changes.json")["groups"]
    before = dict(earlier,**originals())
    assert set(changes)==set(before) and len(before)==9
    for name,row in changes.items():
        assert row==(local["groups"][name] if name in local["groups"] else earlier[name])
        assert row["within_copper_budget"] and row["worst_mohm"]<row["budget_mohm"]
        assert [(p["source"],p["sink"]) for p in row["paths"]]==[
            (p["source"],p["sink"]) for p in before[name]["paths"]]
    print("hv_verify.py  /  115 nets, 119 paths, 18 port sets and 230 coefficients verified",flush=True)


if __name__=="__main__":
    verify()

