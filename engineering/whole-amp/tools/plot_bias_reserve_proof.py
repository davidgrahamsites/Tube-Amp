"""Draw measured terminals from CB-438's saved ngspice traces."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SIM = Path(__file__).resolve().parents[1] / "simulation"
source = SIM / "bias-reserve-proof.json"
rows = json.loads(source.read_bytes())["rows"]
fig, axes = plt.subplots(3, 1, figsize=(9, 8), layout="constrained")
for label, fault, color, style in (("10 µF connected", "healthy", "#166f67", "-"),
                                   ("Open element", "cap open", "#ad5b06", "--"),
                                   ("Shorted element", "cap short", "#684c96", ":")):
    row = next(r for r in rows if r["mains_V"] == 242 and r["fault"] == fault
               and (fault != "healthy" or r["effective_uF"] == 10))
    trace = row["trace"]
    seconds = np.asarray(trace["time_s"]) - .80
    for ax, x, y in ((axes[0], seconds*1000, trace["cap_V"]),
                     (axes[1], seconds*1000, np.asarray(trace["shunt_V"])/2),
                     (axes[2], seconds, trace["cap_V"])):
        ax.plot(x, y, color=color, linestyle=style, linewidth=2.2, label=label)
for ax in axes:
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(axis="y", alpha=.25)
for ax in axes[:2]:
    ax.set_xlim(-20, 85)
    ax.axvspan(5,45,color="#8299a7",alpha=.17)
axes[0].legend(loc="lower right")
axes[0].set(ylabel="Reserve magnitude (V)", title="Applying the test load · shaded interval used to estimate capacitance")
axes[1].set(xlabel="Time from test command (ms)", ylabel="Shunt current (mA)")
axes[2].axhline(35.05, color="#576671", linewidth=1, linestyle="--")
axes[2].set(xlim=(-.04, 2.7), xlabel="Time from test command (s)", ylabel="Reserve magnitude (V)",
            title="Recovery after release · dashed horizontal line marks 35.05 V")
fig.suptitle("EL34 bias reserve during a 50 ms pulse at 242 V mains", fontsize=15)
with matplotlib.rc_context({"svg.hashsalt":"cb438","svg.fonttype":"none"}):
    fig.savefig(source.with_suffix(".svg"),metadata={"Date":None})
