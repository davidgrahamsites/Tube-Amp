"""Illustrate startup handoff and stored rail voltage from the two CB-439 receipts."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SIM = Path(__file__).resolve().parents[1] / "simulation"
transfer = json.loads((SIM / "independent-bias-transfer.json").read_bytes())
residual = json.loads((SIM / "independent-bias-residual.json").read_bytes())
row = next(r for r in transfer["rows"] if r["mains_V"]==198 and r["fault"]=="healthy"
           and r["source_end"]==-1 and r["C_uF"]==10 and r["output_cap_uF"]==10)
trace = row["trace"]
fig, axes = plt.subplots(2,1,figsize=(9,7.8),layout="constrained")
colors = ("#00796b","#97365d","#8b591b","#3856a0")
for field,label,color,style in zip(("aux_V","main_V","grid_V","cap_V"),("Startup divider","Original supply","Grid bus","Reserve"),colors,("-","--","-.",":")):
    axes[0].plot(trace["time_s"],-np.asarray(trace[field]),label=label,color=color,ls=style,lw=2.4)
for time in (5,10,11):
    axes[0].axvline(time,color="#90989a",lw=.8)
axes[0].set(title="198 V mains · test pulse at 5 s, main bias starts at 10 s, startup source switches off at 11 s",
            ylabel="Bias voltage (V)",xlabel="Time from startup (s)")
for r, color in zip(residual["warm"],colors):
    for field,label,style in (("plate_V","plate","-"),("screen_V","screen","--")):
        axes[1].plot(r["time_after_open_s"],r["trace"][field],label=f'{r["mains_V"]} V mains · {label}',color=color,ls=style,lw=2)
axes[1].set(title="Voltage at the EL34 sockets after the main primary opens",
            xlabel="Time after primary contact opens (s)",ylabel="Electrode to cathode (V)")
for ax in axes:
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(axis="y",alpha=.23)
    ax.legend(ncol=2,fontsize=9)
fig.savefig(SIM / "independent-bias-transfer.svg")
plt.close(fig)
