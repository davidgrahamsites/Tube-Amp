"""Draw the measured nominal delay of the shared mute-permission wire."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parents[1]/"results/return-timing-veto.json"


def main():
    report=json.loads(BASE.read_text())
    fig,ax=plt.subplots(figsize=(6.9,3.3),layout="constrained")
    for fault,label,marker,color in (("status","Output driven low","o","#176456"),
                                    ("status_open","Status wire opens","s","#a64e25")):
        rows=sorted((r for r in report["replays"] if r["fault"]==fault and r["max_step_us"]==.1),
                    key=lambda r:r["sense_pF"])
        ax.plot([r["sense_pF"] for r in rows],[r["delay_from_source_us"] for r in rows],
                marker=marker,color=color,label=label)
    ax.axhline(report["two_extra_edges_remaining_us"],color="#67717a",ls="--",
               label="Time left after two extra clock pulses")
    ax.set(xlabel="Capacitance at the detector input (pF)",ylabel="Time to mute permission low (µs)",
           xticks=[5,15,50])
    ax.set_ylim(bottom=0)
    ax.spines[["top","right"]].set_visible(False)
    ax.legend(loc="best",frameon=False,fontsize=8)
    matplotlib.rcParams["svg.hashsalt"]="CB433"
    fig.savefig(BASE.with_suffix(".svg"),metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    main()
