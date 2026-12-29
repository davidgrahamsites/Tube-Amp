"""Draw the range of cold-start results from the CB-481 circuit runs."""
import json
from pathlib import Path

import matplotlib.pyplot as plt

SIM = Path(__file__).resolve().parents[1] / "simulation"


def main():
    result = json.loads((SIM / "parallel-reservoir-start.json").read_bytes())
    mains = (108,120,132,198,220,242)
    plt.rcParams["svg.hashsalt"] = "renegade-cold-bank"
    fig, axes = plt.subplots(1,2,figsize=(9,3.9),layout="constrained")
    for ax, field, label, title in zip(axes, ("bank_peak_V","dwell_margin_s"),
        ("Maximum bank voltage (V)","Seconds before the 7 s request"),
        ("Voltage on both 600 V capacitors","Time left after the required wait"), strict=True):
        for i, supply in enumerate(mains):
            values = [r[field] for r in result["rows"] if r["mains_V"]==supply]
            ax.vlines(i,min(values),max(values),color="#447886",lw=4,alpha=.7)
            ax.scatter([i]*len(values),values,s=12,color="#234559")
        ax.set(xticks=range(len(mains)),xticklabels=mains,xlabel="Mains voltage (V)",ylabel=label,title=title)
        ax.set_xlim(-.5,len(mains)-.5)
        ax.set_ylim(0,625 if field=="bank_peak_V" else 2.4)
        if field=="bank_peak_V":
            ax.axhline(600,color="#924e32",lw=1.2,ls="--")
            ax.text(2.5,573,"600 V rating",ha="center",color="#924e32")
        ax.grid(axis="y",alpha=.23)
    fig.savefig(SIM/"parallel-reservoir-start.svg",metadata={"Date":None})

if __name__=="__main__":
    main()
