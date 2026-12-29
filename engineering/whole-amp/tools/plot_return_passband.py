"""Show how the twelve existing effects-return responses change across frequency."""
from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SIM = Path(__file__).resolve().parents[1]/"simulation"
COLORS = {"At trim temperature":"#475b77","Lowest 20 kHz output":"#187c77","Highest 20 kHz output":"#ae4f28"}


def main():
    result = json.loads((SIM/"return-passband.json").read_text())
    frequencies = np.asarray(result["graph_frequency_Hz"])/1000
    fig, panels = plt.subplots(2,2,figsize=(9.2,5.55),sharex=True,sharey=True)
    fig.subplots_adjust(left=.092,right=.98,top=.78,bottom=.17,hspace=.33,wspace=.13)
    fig.text(.028,.95,"How far does the pedal return move from the original response?",fontsize=16.5,weight="bold")
    fig.text(.028,.9,"One panel per trimmed assembly. Each line shows a different component condition.",fontsize=10)
    for ax, name in zip(panels.flat,dict.fromkeys(r["assembly"] for r in result["rows"]),strict=True):
        ax.axhline(.5,color="#505050",ls="--",lw=1)
        ax.axhline(0,color="#8c9698",lw=.6)
        for row in (r for r in result["rows"] if r["assembly"]==name):
            label=row["condition_label"]
            ax.plot(frequencies,row["graph_signed_error_dB"],color=COLORS[label],lw=1.9,label=label)
            if row["first_crossing_Hz"] is not None:
                ax.plot(row["first_crossing_Hz"]/1000,.5,"o",ms=4,color=COLORS[label])
        ax.set_title(name,loc="left",fontsize=11,weight="bold",pad=4)
        ax.set(xlim=(0,20.4),ylim=(-.13,.82),xticks=[0,5,8,10,15,20],yticks=[0,.25,.50,.75])
        ax.grid(alpha=.12)
        ax.spines[["top","right"]].set_visible(False)
    handles,labels=panels[0,0].get_legend_handles_labels()
    fig.legend(handles,labels,loc="upper left",bbox_to_anchor=(.021,.89),ncol=3,frameon=False,fontsize=9)
    fig.supylabel("Change in gain (dB)",x=.02,y=.48,fontsize=11)
    fig.supxlabel("Frequency (kHz)",y=.085,fontsize=11)
    fig.text(.028,.026,"Dots mark the first +0.50 dB crossing. All twelve traces stay above the −0.50 dB limit.",fontsize=9)
    fig.savefig(SIM/"return-passband.svg",metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    main()
