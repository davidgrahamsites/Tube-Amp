"""Reproduce one delayed-burst sensitivity test. Keep stop times and failed controls."""
from pathlib import Path
import json
import sys
from unittest.mock import patch

import numpy as np

import boot

E = Path(__file__).resolve().parent / "evidence"


def revision(net, trial):
    original = "bypass=0 chgtol=1e-13"
    assert net.count(original) == 1
    if trial == "gate":
        # Only the ideal gate in this one fixture has no other modeled load.
        source = "Egate gate aftercut control 0 1"
        assert [r for r in net.splitlines() if "gate" in r.lower().split()] == [
            source, "Mcut cb482sw gate sense sense QSW"]
        assert ".model QSW NMOS LEVEL=1 VTO=4 KP=0.013333333333333334 LAMBDA=0" in net
        return net.replace(source, "Ggate aftercut gate control 0 .001\nRgate gate aftercut 1000")
    if trial == "cond":
        element = next(l for l in net.splitlines() if l.startswith("Bpilot screen upstream"))
        k = "(V(bypass)*V(bypass)*(3-2*V(bypass)))"
        assert k in element
        return net.replace(element, "Rp screen upstream 105\nBpilot screen upstream I=V(screen,upstream)*" + k + "/0.3")
    extra = {"edge": " itl4=600 vntol=5u gmin=1e-10", "gear": " maxord=1 itl4=400"}
    return net.replace(original, original + extra[trial])


def run(trial, line, mode="smooth", method=11):
    insert, cmd = boot.insert, boot.sp.cmd
    diag = {}

    def alter(d, config, cold=False):
        net = insert(d, config, cold)
        return revision(net, trial) if cold else net

    def measure(s):
        if trial == "gate" and s.startswith("save i(va)"):
            s += " v(gate) v(control) v(aftercut) v(sense)"
        result = cmd(s)
        if s.startswith("tran "):
            time = np.asarray(boot.sp.vector("time"))
            diag["last_samples_s"] = [float(x) for x in time[-6:]]
            diag["min_step_s"] = float(np.diff(time).min())
            if trial == "gate":
                def voltage(n):
                    return np.asarray(boot.sp.vector("v(" + n + ")"))
                err = voltage("gate") - voltage("aftercut") - voltage("control")
                diag["copy_error_V"] = float(np.max(np.abs(err)))
                diag["max_abs_Vgs_V"] = float(np.max(np.abs(voltage("gate") - voltage("sense"))))
            edges = []
            for i in range(4):
                for shift in (0, 18.9e-6):
                    epoch = 13.9998475 + i * .00004 + shift
                    t = time[(time >= epoch - 1e-12) & (time <= epoch + .4e-6 + 1e-12)]
                    edges.append([len(t), float(np.diff(t).max()) if len(t) > 1 else None])
            diag["edge_steps"] = edges
            print(diag, flush=True)
        return result

    with patch.object(boot, "insert", alter), patch.object(boot.sp, "cmd", measure):
        data = boot.simulate(line, 60 if line < 180 else 75, method, mode)
    return dict(data, diagnostics=diag, trial=trial)


if __name__ == "__main__":
    experiment, voltage, switch = sys.argv[1:4]
    record = run(experiment, int(voltage), switch)
    print(json.dumps(record, indent=1, allow_nan=False))
