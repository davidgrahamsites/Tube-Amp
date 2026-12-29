"""Read clamp current and power from the existing CB-335 and CB-336 wet-node fixtures."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
WHOLE_AMP = HERE.parents[1] / "whole-amp"
sys.path.insert(0, str(WHOLE_AMP / "tools"))
from check_mixer_capacitor_fault import EDGE, run, sp

SIM = WHOLE_AMP / "simulation"


def measure(row, fine=False, plot=False):
    case = tuple(row[key] for key in ("rail_V", "direction", "wet_mode", "coupler", "K3",
                                      "corner", "phase_inverter_grid"))
    periodic = tuple(row[k] for k in ("frequency_Hz", "duty", "cycles")) if "frequency_Hz" in row else None
    step = row["step_s"] / (2 if fine else 1)
    end = row["end_s"] if periodic else min(0.003, row["end_s"])
    observed = {}
    send_command = sp.cmd

    def read_before_reset(command):
        if command == "destroy all":
            t = np.asarray(sp.vector("time"))
            v = np.abs(sp.vector("v(wet)"))
            knee = 40 if row["corner"] > 0 else 23
            current = np.maximum(0.0, (v - knee) / 220)
            power = v * current
            observed.update(peak_pair_V=float(v.max()), peak_pair_A=float(current.max()),
                            peak_pair_W=float(power.max()), event_energy_J=float(np.trapezoid(power,t)))
            if plot:
                plot_pulse(t, v, power)
            if periodic:
                hz, _, count = periodic
                energies = []
                for i in range(count):
                    lo, hi = EDGE+i/hz, EDGE+(i+1)/hz
                    inside = (t>lo) & (t<hi)
                    energies.append(float(np.trapezoid(np.r_[np.interp(lo,t,power),power[inside],np.interp(hi,t,power)],np.r_[lo,t[inside],hi])))
                observed["max_cycle_mean_W"] = max(energies)*hz
        return send_command(command)

    with patch.object(sp, "cmd", read_before_reset):
        run(case, step=step, end=end, wet_offset=row["wet_offset_s"], periodic=periodic)
    return dict(case=case, step_s=step, end_s=end, offset_s=row["wet_offset_s"], periodic=periodic, **observed)


def plot_pulse(time, voltage, power):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    time_ms = (time - EDGE) * 1000
    figure, axes = plt.subplots(2, 1, figsize=(7.3, 4.4), sharex=True, layout="constrained")
    axes[0].plot(time_ms, voltage, color="#006a64", linewidth=1.9)
    axes[1].plot(time_ms, power, color="#a14319", linewidth=1.9)
    axes[0].set_ylabel("Clamp pair (V)")
    axes[1].set_ylabel("Pair power (W)")
    axes[1].set_xlabel("Time after fault edge (ms)")
    axes[0].set_title("Spring output reversal with both PA coupling capacitors shorted", fontsize=12)
    for axis in axes:
        axis.set_xlim(-0.1, 2.9)
        axis.grid(color="#ccd6d8", linewidth=0.65)
        axis.spines[["right","top"]].set_visible(False)
    figure.savefig(HERE / "wet-clamps-fault.svg", metadata={"Date": None})
    plt.close(figure)


def main():
    isolated = json.loads((SIM/"mixer-capacitor-fault.json").read_text())
    repeated = json.loads((SIM/"mixer-working-voltage.json").read_text())
    singles = isolated["rows"] + [r for c in isolated["timing_and_refinements"] for r in c["phase"]]
    summary = {}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for name, source in (("isolated", singles), ("repeated", repeated["rows"])):
            trials = list(pool.map(measure, source, chunksize=5))
            keys = ["peak_pair_A", "peak_pair_W", "peak_pair_V"] + (["max_cycle_mean_W"] if name=="repeated" else ["event_energy_J"])
            worst = {k:max(range(len(trials)),key=lambda i:trials[i][k]) for k in keys}
            indices = sorted(set(worst.values()))
            refined = dict(zip(indices,pool.map(partial(measure,fine=True),[source[i] for i in indices])))
            if name == "isolated":
                measure(source[worst["event_energy_J"]], fine=True, plot=True)
            summary[name] = {"trials":len(source),"maxima":{k:{"original":trials[i],"halved_step":refined[i]} for k,i in worst.items()}}
    files = [SIM / "mixer-capacitor-fault.json", SIM / "mixer-working-voltage.json",
             WHOLE_AMP / "tools/check_mixer_capacitor_fault.py", Path(__file__).resolve()]
    summary["input_sha256"] = {
        str(p.relative_to(WHOLE_AMP.parents[1])): hashlib.sha256(p.read_bytes()).hexdigest() for p in files
    }
    (HERE/"wet-clamps-stress.json").write_text(json.dumps(summary, indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
