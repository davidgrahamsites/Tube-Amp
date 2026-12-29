"""Reduce the bare-board four-port response to two balanced pickup modes."""
from pathlib import Path
import json
import sys
import numpy as np


def values(s):
    d1, d2 = s[2, :2] - s[3, :2]
    same, opposite = (d1 + d2) / 2, (d1 - d2) / 2
    assert np.allclose([same + opposite, same - opposite], [d1, d2], atol=1e-16)
    assert np.isclose(abs(same)**2 + abs(opposite)**2,
                      (abs(d1)**2 + abs(d2)**2) / 2, atol=1e-24)
    def db(v):
        return float(20 * np.log10(abs(v))) if v != 0 else None
    return dict(together_dB=db(same), opposite_dB=db(opposite),
                together=[same.real, same.imag], opposite=[opposite.real, opposite.imag],
                transfer_reciprocity=float(abs(s[2:, :2] - s.T[2:, :2]).max()),
                reciprocity_max=float(abs(s - s.T).max()),
                largest_singular_value=float(np.linalg.svd(s, compute_uv=False)[0]))


def read_sweep(path):
    rows = path.read_text().splitlines()
    assert any(r.strip().upper() == "# HZ S RI R 50" for r in rows)
    fields = [float(t) for line in rows if not line.startswith(("!", "#")) for t in line.split()]
    a = np.array(fields).reshape(-1, 33)
    assert np.all(np.isfinite(a))
    return a[:, 0], (a[:, 1::2] + 1j * a[:, 2::2]).reshape(-1, 4, 4)


def summarize(table, convergence):
    freq, response = read_sweep(table)
    conv = json.loads(convergence.read_text())
    passes = []
    for row in conv["passes"]:
        data = np.array(row["S_ports"][0]).reshape(4, 4, 2)
        matrix = data[:, :, 0] + 1j * data[:, :, 1]
        ports = matrix[2:, :2].ravel()
        passes.append(dict(step=row["pass"], tetrahedra=row["tets"],
                           single_ended=[[s.real, s.imag] for s in ports], **values(matrix)))
    return dict(converged=conv["converged"], passes=passes,
                sweep=[dict(MHz=f/1e6, **values(s)) for f, s in zip(freq, response)])


if __name__ == "__main__":
    result = summarize(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(result, indent=2, allow_nan=False))
