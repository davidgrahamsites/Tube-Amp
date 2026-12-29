"""Check Hertzon port data for sensitivity to the last two mesh refinements."""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from coupling import read_sweep, values

LIMIT = 0.10


def change(a, b):
    scale = max(abs(a), abs(b))
    return float(abs(b - a) / scale) if scale > 0 else None


def assess(conv, touchstone=None):
    assert conv["max_delta_s"] == 0.002
    freqs = conv["frequencies"]
    trials = []
    for i, hz in enumerate(freqs):
        previous = None
        history = []
        for item in conv["passes"]:
            raw = np.array(item["S_ports"][i], float).reshape(4, 4, 2)
            matrix = raw[:, :, 0] + 1j * raw[:, :, 1]
            metrics = values(matrix)
            modes = [complex(*metrics[k]) for k in ("together", "opposite")]
            shift = [change(x, y) for x, y in zip(previous, modes)] if previous else None
            reverse = values(matrix.T)
            reverse_error = [change(complex(*reverse[k]), v)
                             for k, v in zip(("together", "opposite"), modes)]
            history.append(dict(step=item["pass"], tets=item["tets"], delta_s=item.get("delta_s"),
                                shift=shift, reverse_error=reverse_error, **metrics))
            previous = modes
        if touchstone:
            f, s = read_sweep(touchstone)
            k = np.flatnonzero(f == hz)
            assert len(k) == 1
            np.testing.assert_allclose(matrix, s[k[0]], rtol=2e-9, atol=1e-16)
        settled = len(history) >= 3 and all(
            v is not None and v <= LIMIT for row in history[-2:] for v in row["shift"])
        trials.append(dict(MHz=hz / 1e6, stable=settled, history=history))
    return dict(converged=conv['converged'], stop=conv.get('stop_reason'),
                memory=conv.get('memory_guard'), points=trials)


def read(file):
    return json.loads(Path(file).read_text())


def report(name, case):
    print(name, case["stop"], case["converged"])
    for point in case['points']:
        print(point["MHz"], 'MHz', 'stable', point['stable'])
        for row in point["history"]:
            print(row['step'],row["tets"],"%.5g" % (row["delta_s"] or 0),
                  "%.2f %.2f" % (row["together_dB"],row["opposite_dB"]),
                  [round(100*v,2) for v in row["shift"] or [] if v is not None],
                  "reverse", [round(100*v,2) for v in row["reverse_error"] if v is not None])


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        report(arg, assess(read(arg)))
