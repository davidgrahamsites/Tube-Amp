"""Show the voltage hidden by a nearly discharged series capacitor bank."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SIM=Path(__file__).resolve().parents[1]/"simulation"
row=next(r for r in json.loads((SIM/"residual-monitor-decay.json").read_bytes())["rows"] if "trace" in r)
trace=row["trace"]
fig,axes=plt.subplots(2,1,figsize=(9,6.8),layout="constrained")
for ax in axes:
    for field,label,color,style in (("bank_V","Whole bank","#19716c","-"),("upper_V","Upper capacitor","#a65812","--"),("mid_V","Lower capacitor","#7050a0","-.")):
        ax.plot(trace["time_s"],trace[field],label=label,color=color,ls=style,lw=2.2)
    ax.set_ylabel("Voltage (V)")
    ax.grid(axis="y",alpha=.24)
    ax.spines[["top","right"]].set_visible(False)
axes[0].set(xlim=(0,480),title="480 V passive bank · upper balancing resistor open · capacitance +20%")
axes[0].legend(ncol=3)
axes[1].axhspan(-4,4,color="#89acaa",alpha=.16)
for key,color in (("total_first_low_s","#19716c"),("first_bank_and_sections_dwell_s","#a65812")):
    axes[1].axvline(row[key],color=color,ls=":",lw=1.5)
axes[1].set(xlim=(175,460),ylim=(-17,22),xlabel="Time in the passive discharge model (s)",
            title=f'Whole bank reaches 4 V at {row["total_first_low_s"]:.2f} s · section check completes at {row["first_bank_and_sections_dwell_s"]:.2f} s')
fig.savefig(SIM/"residual-monitor-decay.svg")
plt.close(fig)
