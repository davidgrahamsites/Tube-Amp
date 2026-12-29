"""Check provenance, port identities and integrated copper heat without solving."""
from pathlib import Path
from spread_transfer import BASE, CHECK, CHANGED, GEO, MANIFEST, PARENT, RESULT, SIGNED, SOURCE, inputs
from spread_build import PATCH, read, sha
import numpy as np


def verify(stage):
    check = read(CHECK)
    assert check["patch_sha256"]==sha(PATCH)
    assert check["audit"]["all_parts_equal_to_plug"]==212
    assert check["erc_drc"]==read(PARENT/"checks.json")["erc_drc"]
    data = read(stage/MANIFEST)
    assert data["inputs"]==inputs() and data["source_hash"]==sha(SOURCE)
    assert all(sha(stage/k)==h for k,h in data["products"].items())
    assert data["pcb_hash"]==check["audit"]["board_hash"]
    base = read(PARENT/MANIFEST)
    assert data["mating_source"]==BASE==base["pcb_hash"]
    actual = data["copper"]["trial"]
    old = base["copper"]["trial"]
    assert len(old)==len(actual)==115 and set(old)==set(actual)
    assert sorted(k for k in old if old[k]!=actual[k])==data["changes_since_mating"]==sorted(CHANGED)
    assert data["copper"]["reference"]==base["copper"]["reference"]
    assert sorted(n for n,h in data["copper"]["reference"].items() if h!=actual[n])==data["copper"]["changed"]
    assert read(stage/GEO.name)["parts"]==read(PARENT/GEO.name)["parts"]
    assert read(stage/GEO.name)["audit_hash"]==sha(CHECK)
    for name in ("power-foil.json","power-ports.json","power-plane.json",GEO.name,"branch-changes.json"):
        assert read(stage/name)["pcb_hash"]==data["pcb_hash"]
    ground = read(stage/"power-plane.json")["group"]
    assert ground==read(PARENT/"power-plane.json")["group"]
    assert ground["full_plane"] and ground["grid_mm"]==.075 and ground["residual"]<1.e-6
    enable = read(stage/"power-enable.json")
    assert enable["geometry_hash"]==data["pcb_hash"]
    assert sha(stage/"power-enable.npz")==sha(PARENT/"power-enable.npz")==enable["basis_hash"]
    before = read(PARENT/"power-foil.json")["groups"]
    after = read(stage/"power-foil.json")["groups"]
    assert set(after)==set(before) and len(before)==119
    assert before["GND"]==after["GND"]
    after["GND"] = before["GND"] = ground
    total = 0
    for name,row in after.items():
        prior = before[name]
        assert all(row[k]==prior[k] for k in ("source","sink","calculation_A","grid_mm"))
        if row["net"] not in CHANGED:
            assert prior==row
        assert row["watts"]>=0 and row["residual"]<1.e-6 and not row["warnings"]
        watts = sum(x[-1] for x in row["tile_W"]+row["hole_W_by_layer"])
        assert abs(watts-row["watts"])<max(1.e-13,.00051*row["watts"])
        total+=1
    old_ports = read(PARENT/"power-ports.json")
    new_ports = read(stage/"power-ports.json")
    assert new_ports["basis_file_hash"]==sha(stage/"power-ports.npz")
    with np.load(stage/"power-ports.npz",allow_pickle=False) as basis, \
         np.load(PARENT/"power-ports.npz",allow_pickle=False) as original:
        assert set(basis.files)==set(original.files)==set(new_ports["groups"])==set(old_ports["groups"])
        for name,group in new_ports["groups"].items():
            prior = old_ports["groups"][name]
            assert all(group[k]==prior[k] for k in ("anchor","sinks","elements","grid_mm"))
            rows = basis[name]
            if name not in SIGNED:
                assert group==prior and np.array_equal(rows,original[name])
            assert np.isfinite(rows).all() and group["residual"]<1.e-6
            assert rows.shape==(group["rows"],4+len(group["elements"]))
            matrix = np.array(group["terminal_ohm"])
            sums = np.array([matrix[i,j] if i==j else matrix[i,j]+matrix[j,i] for i,j in group["elements"]])
            assert np.max(np.abs(sums-rows[:,4:].sum(axis=0)))<max(1.e-9,3.e-5*matrix.max())
            total+=len(sums)
    changed = read(stage/"branch-changes.json")["groups"]
    previous = read(PARENT/"branch-changes.json")["groups"]
    for n,row in changed.items():
        if n not in CHANGED:
            assert row==previous[n]
        assert row["within_copper_budget"] and row["worst_mohm"]<row["budget_mohm"]
        def endpoints(d):
            return [(p["source"],p["sink"]) for p in d["paths"]]
        assert endpoints(row)==endpoints(previous[n])
    assert total==230
    print("spread_verify.py  /  all 115 nets, 119 paths, 18 port sets and 230 coefficients verified",flush=True)


if __name__=="__main__":
    verify(RESULT)

