"""Draw the installed resistance limits for the three available U4 sample pairs."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS = Path(__file__).resolve().parents[1]/"results"


def main():
    data = json.loads((RESULTS/"control-feed-resistance.json").read_bytes())
    wire = json.loads((RESULTS/"control-feed-wirewound.json").read_bytes())
    sets = {name:family["trials"][-1] for name,family in data["families"].items()}
    sample = wire["cases"]["screened"]
    sets["Vishay 3.3, screened"] = dict(installed_pair_ohm=sample["installed_pair_ohm"], **sample["steady"])
    with plt.rc_context({"svg.fonttype":"none","svg.hashsalt":"renegade-cb485"}):
        fig,ax=plt.subplots(figsize=(8.1,3.65),layout="constrained")
        lo,hi=data["allowable_installed_pair_ohm"]
        ax.axvspan(lo,hi,color="#d5e9dd")
        for value in (lo,hi):
            ax.axvline(value,color="#367353",linestyle="--",linewidth=1.4)
        labels=[]
        for i,(name,trial) in enumerate(sets.items()):
            left,right=trial["installed_pair_ohm"]
            color="#145952" if trial["cases"]==trial["passed"] else "#963c23"
            ax.hlines(i,left,right,color=color,lw=4)
            ax.scatter([left,right],[i,i],s=26,color=color,zorder=3)
            ax.annotate(f"{left:.3f}",(left,i),xytext=(-1,9),textcoords="offset points",ha="center",fontsize=9)
            ax.annotate(f"{right:.3f}",(right,i),xytext=(1,9),textcoords="offset points",ha="center",fontsize=9)
            labels.append(name.replace("3.3", "3.3 Ω").replace("3.6", "3.6 Ω"))
        ax.set(ylim=(len(labels)-.45,-.55),xlim=(5.65,8.5),yticks=range(len(labels)),yticklabels=labels,
               xlabel="Combined installed resistance of R801 and R802 (Ω)",
               title="Green area meets the U4 input and regulator heat checks")
        ax.spines[["right","top"]].set_visible(False)
        fig.savefig(RESULTS/"control-feed-resistance.svg",metadata={"Date":None})
        plt.close(fig)


if __name__ == "__main__":
    main()
