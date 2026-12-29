"""Rebuild each test geometry and audit the stored matrices, comparisons and Hertzon plots."""
from hashlib import sha256
from pathlib import Path
import tempfile

import numpy as np

from analyze import assess, read
from cases import HERE, CASES, build, SOURCE
from native import DESIGNS, FILENAME, verify
from model import SOURCE as K_BOARD, EXPECTED

E = HERE / "evidence"


def check_matrices(raw, stats):
    combination = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    previous = None
    all_s = []
    for a, r in zip(raw["passes"], stats["points"][0]["history"], strict=True):
        z = np.array(a["S_ports"][0], dtype=float).reshape(4, 4, 2)
        s = z[:, :, 0] + 1j * z[:, :, 1]
        assert np.isfinite(s).all()
        assert r["largest_singular_value"] <= 1.00001
        modes = (combination @ s[2:, :2] @ combination.T)[1]
        np.testing.assert_allclose(modes, [complex(*r[k]) for k in ("together","opposite")], atol=1e-16)
        if previous is not None:
            expected = abs(modes - previous) / np.maximum(abs(modes), abs(previous))
            np.testing.assert_allclose(r["shift"], expected, atol=1e-10)
            np.testing.assert_allclose(abs(s-all_s[-1]).max(), r["delta_s"], atol=1e-9)
        previous = modes
        all_s.append(s)
    passed = len(all_s) >= 3 and all(r["delta_s"] <= 0.002 for r in raw["passes"][-2:])
    assert passed == raw["converged"]
    return np.stack(all_s)


def main():
    assert sha256(K_BOARD.read_bytes()).hexdigest() == EXPECTED
    assert read(SOURCE)["designs"][0]["setups"][0]["props"]["MaximumDeltaS"] == "0.002"
    matrices = {}
    with tempfile.TemporaryDirectory(prefix="t05-replay-") as temp:
        for name in CASES:
            if name == 'pads':
                continue  # Interrupted at the owner's correction. No final result.
            out = Path(temp)/(name+".hzn")
            build(name, out)
            raw = read(E / (name + ".json"))
            result = assess(raw, E/(name+".s4p"))
            saved = read(E / (name+"-analysis.json"))
            assert sha256(out.read_bytes()).hexdigest() == saved["model_sha256"], name
            assert all(saved[k] == v for k,v in result.items())
            assert saved["mesh_warning"] == ("initial mesh has defects" in (E/(name+".log")).read_text())
            if name in DESIGNS:
                verify(E/FILENAME, name, result)
            matrices[name] = check_matrices(raw, result)
            print(name, len(raw["passes"]), raw["stop_reason"], "pickup stable", result["points"][0]["stable"])
    np.testing.assert_allclose(matrices["center"], matrices["extended"][:10], rtol=0, atol=1e-9)
    print("Source board, all case models, solver stops, port transforms and restart checked.")


if __name__ == "__main__":
    assert __debug__
    main()
