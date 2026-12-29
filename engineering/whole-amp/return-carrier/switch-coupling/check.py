"""Check local evidence without starting a solver or touching the original boards."""
from hashlib import sha256
from pathlib import Path
import json

import numpy as np

from coupling import read_sweep, summarize, values

MODULE = Path(__file__).resolve().parent
ROOT = MODULE.parents[3]
FOLDER = MODULE / "evidence"


def read(name):
    return json.loads((FOLDER / name).read_text())


def copper():
    data = read("boundary-check.json")
    assert len(data["results"]) == 6
    hashes = {Path(name).stem: sha256((ROOT / name).read_bytes()).hexdigest()
              for name in data["inputs"]}
    assert sum(row["plated_centers"] for row in data["results"]) == 290
    assert sum(row["pinch_count_before"] for row in data["results"]) == 30
    for r in data["results"]:
        assert r["source_sha256"] == hashes[r["board"]]
        assert r["pieces"][0] == r["pieces"][1] == r["gerber_islands"]
        assert len(set(r["holes"] + [r["holes_sampled_arc"], r["gerber_holes"]])) == 1
        assert r["pinch_count_after"] == r["contact_change_sampled_arc"] == r["changed_centers"] == 0
        assert r["arc_min_neighbor_um"] > 0 and r["valid_sampled_arc"]
        assert r["gerber_normalized_xor_ppm"] < 0.1
    print("Both board hashes, six islands and 290 plated contacts checked.")


def ports():
    d = read("T05-K.hzn")["designs"][0]
    expected = ["U2_pad23", "U2_pad21", "U2_pad10", "U2_pad11"]
    assert [p["name"] for p in d["excitations"]] == expected
    assert [p["name"] for p in read("T05-K.hznresults/T05_K_U2/U2/ports.json")] == expected
    for k, port in enumerate(d["excitations"], 1):
        attrs = port["props"]
        assert port["enabled"] and int(attrs["PortNumber"]) == k
        assert attrs["Impedance"] == "50ohm"
        assert [a.split(",")[-1] for a in attrs["IntegrationLine"].split(";")] == ["stk_In1_Cu_zs", "stk_F_Cu_zs"]
    assert read("installation.json")["packages"]["hertzon"] == read("mcp.json")["server"]["version"]
    assert read("mcp.json")["get_context"] == "passed"
    print("Four port names, numbers, directions and impedances checked.")


def math_check():
    # Independent orthonormal basis change for the receiver and transmitter.
    t = np.array([[1., -1.], [1., 1.]]) / np.sqrt(2)
    rng = np.random.default_rng(480)
    for _ in range(16):
        m = rng.normal(size=(4, 4)) + 1j * rng.normal(size=(4, 4))
        out = values(m)
        expected = t @ m[2:, :2] @ t.T
        actual = [complex(*out[key]) for key in ("opposite", "together")]
        np.testing.assert_allclose(actual, expected[0], atol=1e-15)
    print("Independent mixed-mode matrix check passed on 16 complex cases.")



def results():
    from hertzon.model.design import Project
    from hertzon.solver.expressions import eval_trace
    from hertzon.solver.parametric import _setup_keys, _is_current
    from hertzon.solver.results import ResultStore
    folder = FOLDER / "T05-K.hznresults/T05_K_U2/U2"
    p = Project.load(FOLDER / "T05-K.hzn")
    assert _is_current(folder, _setup_keys(p, "T05_K_U2", "U2"))
    data = ResultStore(folder).sparams("EdgeBand")
    assert np.allclose(data["z0"], 50.0)
    vias = read("vias.json")
    assert vias["warnings_matched"] == read("mcp.json")["overlap_warnings"] == 702
    assert sum(r["via_count"] for r in vias["checks"]) == 702 and all(not r["shared_volumes"] for r in vias["checks"])
    report = {}
    for tag, path, conv in [("primary", folder / "EdgeBand.s4p", folder / "convergence.json"),
                            ("refined", FOLDER / "local.s4p", FOLDER / "local-convergence.json")]:
        freq, response = read_sweep(path)
        np.testing.assert_allclose(freq, np.array([10, 25, 50, 100, 150, 200]) * 1e6)
        rows = summarize(path, conv)
        if tag == "primary":
            np.testing.assert_allclose(data["S"], response, rtol=1e-9)
            assert len(p.designs[0].reports) == 2
            for r, key in zip(p.designs[0].reports, ["together_dB", "opposite_dB"]):
                x, y = eval_trace(data, r.traces[0])
                np.testing.assert_allclose(x, freq)
                np.testing.assert_allclose(y, [a[key] for a in rows["sweep"]], rtol=0, atol=1e-6)
        assert max(a["largest_singular_value"] for a in rows["sweep"]) <= 1.00001
        report[tag] = rows
        print(tag, "points", len(freq), "converged", rows["converged"])
    assert report["primary"]["passes"][-1]["tetrahedra"] != report["refined"]["passes"][-1]["tetrahedra"]
    assert report == read("coupling.json")
    print("Native model, report expressions, two sweeps and saved calculations match.")

if __name__ == "__main__":
    assert __debug__, "Keep assertions enabled"
    copper()
    ports()
    math_check()
    results()
