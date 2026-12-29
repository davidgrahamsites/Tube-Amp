"""Challenge the saved dual-grid results without issuing any files or changing a board."""
import hashlib
from copy import deepcopy
from math import isclose

from width import BASE, ROOT, BOARD, EVIDENCE, HERE, CONTROL, NET, FLAGS, lock, reroute, read, sha
from screen import NAMES, BRANCHES, HOLD, control


def verify(record):
    assert record["parent"] == BASE and record["project"] == sha(CONTROL)
    assert record["candidate"] == "4bf7a5ee38d10ccb138a0d64a85fabec639f199164eabc7bd79aa8493522bd1b"
    assert record["inputs"] == sha(BRANCHES) and record["failed_screen"] == sha(HOLD)
    assert record["factory"] == sha(HERE / "width.py") and record["screen"] == sha(HERE / "screen.py")
    assert all(record[k] == v for k,v in FLAGS.items())
    assert record["control_mohm"] == control()
    assert record["limit_mohm"] == 25 and record["target_mohm"] == 22
    assert sorted(record["copper"]["changed"]) == ["+5V", NET]
    assert set(record["paths"]) == set(NAMES)
    assert all(record["kicad"][k] == 0 for k in ("violations", "ignored_checks",
               "unconnected_items", "schematic_parity"))
    groups = read(BRANCHES)["groups"]
    samples = 0
    for name, grids in record["paths"].items():
        group = groups[name]
        assert set(grids) == {"0.05", str(group["cell_mm"])}
        for h, rows in grids.items():
            assert float(h) == rows["cell_mm"] and rows["amp"] == .25 and rows["budget_mohm"] == 25
            assert rows["within_copper_budget"]
            assert rows["worst_mohm"] == max(p["reduced"]["mohm"] for p in rows["paths"])
            for path, old in zip(rows["paths"], group["paths"], strict=True):
                assert (path["source"], path["sink"]) == (old["source"], old["sink"])
                for case in ("nominal", "reduced"):
                    result = path[case]
                    r = result["mohm"]
                    assert 0 < r <= 22 and result["residual"] < 1e-6 and not result["warnings"]
                    assert isclose(result["drop_mV"], .25*r)
                    assert isclose(result["mW"], .25**2*r)
                    assert isclose(result["integral_mW"], result["mW"], rel_tol=1e-5)
                    samples += 1
    assert samples == 28


if __name__ == "__main__":
    assert __debug__
    lock()
    data = read(EVIDENCE / "screen.json")
    stage = reroute((ROOT / BOARD).read_text()).encode()
    assert hashlib.sha256(stage).hexdigest() == data["unfilled"]
    verify(data)
    for key, bad in (("mohm", 25.1), ("warnings", ["bad link"]), ("drop_mV", 0), ("residual", .1)):
        copy = deepcopy(data)
        copy["paths"]["BRK_OUT"]["0.05"]["paths"][0]["reduced"][key] = bad
        try:
            verify(copy)
        except AssertionError:
            continue
        raise RuntimeError(f"Undetected change in {key}")
    print("confirm.py 28 model results, 4 rejected controls, original PCB unchanged")
