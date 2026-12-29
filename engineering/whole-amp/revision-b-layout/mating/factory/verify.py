"""Audit the handoff without launching a new solver or changing any input."""

import json
import numpy as np
from work import B1, E, OUT, PLAN, SOURCE, read, sha, source_checks
from xml.etree import ElementTree



def verify():
    from mechanics import go
    current,_,_ = go()
    assert json.loads(json.dumps(current)) == read(OUT / "sweep.json")
    for name in ("withdrawal.svg", "neighbors.svg", "bend.svg"):
        assert ElementTree.parse(OUT / name).getroot().tag.endswith("svg")
    check = read(OUT / "checks.json")
    assert check["inputs"] == source_checks()
    assert check["patch_sha256"] == sha(OUT / "j1109.patch")
    assert check["audit"]["fixed"] == 205 and check["audit"]["footprint_count"] == 212
    assert set(check["audit"]["changed"]) == set(read(PLAN)["origins"]) - {"J1109"}
    report = read(OUT / "thermal-inputs.json")
    identity = check["audit"]["board_hash"]
    assert report["pcb_hash"] == identity and report["source_hash"] == sha(SOURCE)
    assert all(sha(OUT/name)==key for name,key in report["products"].items())
    from thermal import reserve
    assert report["inputs"] == reserve()
    status = report["copper"]
    assert sorted(k for k,v in status["reference"].items() if status["trial"][k]!=v) == status["changed"]
    assert len(status["reference"]) == len(status["trial"]) == 115
    foil = read(OUT / "power-foil.json")
    ports = read(OUT / "power-ports.json")
    ground = read(OUT / "power-plane.json")
    enable = read(OUT / "power-enable.json")
    geom = read(OUT / "power-geometry.json")
    previous = read(E / "power-foil.json")
    old_ports = read(E / "power-ports.json")
    assert all(v["pcb_hash"]==identity for v in (foil,ports,ground,geom))
    assert geom["parts"] == {**read(E / "power-geometry.json")["parts"], **check["audit"]["changed"]}
    assert ports["revision"] == foil["revision"] == enable["revision"] == ground["revision"]
    assert ports["basis_file_hash"] == sha(OUT / "power-ports.npz")
    assert enable["basis_hash"] == sha(OUT / "power-enable.npz")
    assert enable["geometry_hash"] == identity
    assert ground["group"]["full_plane"] and not ground["group"]["warnings"]
    assert ground["group"]["grid_mm"] == .075 and ground["group"]["residual"] < 1e-6
    assert ground["solver_hash"]==sha(B1/"current/plane.py")
    assert foil["tile_mm"]==ports["tile_mm"]==.5
    assert set(foil["groups"])==set(previous["groups"])
    assert set(ports["groups"])==set(old_ports["groups"])
    foil["groups"]["GND"] = ground["group"]
    check_count = 0
    with np.load(OUT / "power-ports.npz",allow_pickle=False) as data, \
         np.load(E / "power-ports.npz",allow_pickle=False) as original:
        assert set(data.files)==set(ports["groups"])
        for name,record in ports["groups"].items():
            table = data[name]
            assert table.shape == (record["rows"],4+len(record["elements"]))
            assert np.isfinite(table).all() and record["residual"]<1e-6
            prior = old_ports["groups"][name]
            assert all(record[k]==prior[k] for k in ("anchor","sinks","elements","grid_mm"))
            if name not in status["changed"]:
                assert np.array_equal(original[name],table)
            response = np.array(record["terminal_ohm"])
            energy = np.array([response[i,j] if i==j else response[i,j]+response[j,i]
                               for i,j in record["elements"]])
            assert np.max(np.abs(energy-table[:,4:].sum(axis=0))) < max(1e-9,3e-5*response.max())
            check_count += len(energy)
    for name, row in foil["groups"].items():
        prior = previous["groups"][name]
        assert all(row[k]==prior[k] for k in ("source","sink","calculation_A"))
        if row["net"] not in status["changed"]:
            assert row == prior
        assert row["residual"] < 1e-6 and row["watts"] >= 0
        total = sum(p[-1] for p in row["tile_W"]+row["hole_W_by_layer"])
        assert abs(row["watts"]-total) < max(1e-13,row["watts"]*.00051)
        check_count += 1
    print(len(foil["groups"]), "paths,", len(ports["groups"]),
          "port sets,",check_count,"integrated coefficients")
    print("J1107.1 to C29.2",ground["group"]["mohm"],"milliohm",identity)


if __name__ == "__main__":
    verify()

