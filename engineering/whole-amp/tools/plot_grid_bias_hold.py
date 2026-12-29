"""Plot a matched C28 short at 242 V with and without a grid-bias reservoir."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SIM = Path(__file__).resolve().parents[1] / "simulation"


def component_comparison():
    component = json.loads((SIM/"grid-bias-hold-component-faults.json").read_bytes())["rows"]
    branch = json.loads((SIM/"grid-bias-hold-branch.json").read_bytes())["rows"]
    names = ("C28 short", "hold diode open", "hold capacitor short")
    parts = {r["fault"]:r["actions"] for r in component}
    resistor = {r["fault"]:r for r in branch if r["mains_V"]==242}
    series = [
        ("Direct capacitor · upstream and current", "#a2452b", [parts[n]["upstream plus current"] for n in names]),
        ("Direct capacitor · both bias nodes and current", "#846594", [parts[n]["both bias nodes plus current"] for n in names]),
        ("100 kΩ branch · both bias nodes and current", "#267254", [resistor[n] for n in names]),
    ]
    fig,ax=plt.subplots(figsize=(7.5,4),layout="constrained")
    groups=np.arange(len(names))
    for i,(label,color,rows) in enumerate(series):
        values=[max(r["thermal"]["plate_"+side]["max_100ms_W"] for side in "ab") for r in rows]
        bars=ax.barh(groups+.23*(i-1),values,height=.18,label=label,color=color)
        ax.bar_label(bars,labels=[f"{v:.1f}" for v in values],padding=3,fontsize=8)
    ax.axvline(25,color="#444",ls="--",lw=1)
    ax.set(xlim=(0,52),yticks=groups,yticklabels=("Original C28 short","Charging diode open","Hold capacitor short"),
           xlabel="Hotter EL34 · peak 100 ms mean plate power (W)",title="Which faults does the grid-bias reservoir protect against? · 242 V")
    ax.invert_yaxis()
    ax.legend(frameon=False,ncol=1,fontsize=8,loc="upper left",bbox_to_anchor=(0,-.2))
    ax.spines[["top","right"]].set_visible(False)
    fig.savefig(SIM/"grid-bias-component-faults.svg",metadata={"Date":None})
    plt.close(fig)


def main():
    old = json.loads((SIM/"output-bias-loss.json").read_bytes())
    new = json.loads((SIM/"grid-bias-hold.json").read_bytes())
    original = next(r for r in old["closed"] if r["mains_V"]==242 and r["fault"]=="C28 short" and r["command_source"].startswith("ideal"))
    selected = sorted((r for r in new["closed"] if r["mains_V"]==242 and r["fault"]=="C28 short"),key=lambda r:r["trial"][0])
    fig, axes = plt.subplots(3,1,figsize=(7.5,7.2),layout="constrained",sharex=True)
    axes[0].set_title("Quiet amp at 242 V · original bias capacitor C28 shorts")
    for row,color,label in [(original,"#a2452b","No hold-up"),(selected[0],"#846594","1.76 µF effective"),(selected[-1],"#267254","8.0 µF effective")]:
        q=row["trace"]
        if row is original:
            t=np.asarray(q["time_after_fault_ms"])/1000
            grid,rail=q["bias_V"],q["rail_V"]
        else:
            t=np.asarray(row["time_s"])-.8
            grid,rail=q["bias_grid"],q["b_main"]
        plate=np.maximum(q["plate_a"],q["plate_b"])
        for ax,y in zip(axes,(grid,rail,plate)):
            ax.plot(t,y,lw=1.8,color=color,label=label)
    axes[0].legend(frameon=False,ncol=3,fontsize=8)
    axes[0].set_ylabel("Grid supply (V)")
    axes[1].set_ylabel("Main rail (V)")
    axes[2].set_ylabel("100 ms plate mean (W)")
    axes[2].axhline(25,ls="--",color="#555",lw=1)
    axes[2].text(.91,25.8,"25 W screen",ha="right",fontsize=8)
    axes[2].set(xlim=(0,.95),xlabel="Time since bias fault (s)")
    for ax in axes:
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(axis="y",alpha=.12)
    matplotlib.rcParams["svg.hashsalt"]="CB437"
    fig.savefig(SIM/"grid-bias-hold.svg",metadata={"Date":None})
    plt.close(fig)
    component_comparison()


if __name__=="__main__":
    main()
