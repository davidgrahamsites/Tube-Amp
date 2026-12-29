"""Show why the same instruments resolve some transformer loss readings and miss others."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

SIM = Path(__file__).resolve().parents[1] / "simulation"


def main():
    data = json.loads((SIM/"return-winding-power-checks.json").read_bytes())
    rows = {r["load"]:r for r in data["rows"] if r["Hz"] == 1000}
    plt.rcParams.update({"svg.fonttype":"none", "svg.hashsalt":"renegade-cb469", "font.size":11})
    fig, axes = plt.subplots(2, 1, figsize=(8.1,4.35), layout="constrained")
    fig.suptitle("Can the instruments resolve the transformer loss?", ha="left", x=0.04,
                 fontweight="bold", fontsize=15)
    for ax, (key, label, extent) in zip(axes, (("light","200 kΩ load",(-1.65,1.65)), ("heavy","2.74 kΩ load",(-28,267)))):
        row=rows[key]
        lo,hi = (w*1e6 for w in row["transformer_loss_W_interval"])
        known = row["known_copper_W"]*1e6
        color = "#24696b" if lo > 0 else "#974b23"
        ax.set_xlim(*extent)
        ax.set_ylim(-0.36,0.55)
        ax.axvline(0, color="#4d5358",ls="--",lw=1.3,zorder=2)
        ax.hlines(0,lo,hi,color=color,lw=6)
        ax.plot([lo,hi],[0,0],marker="|",linestyle="none",ms=13,color=color)
        ax.plot(known,0,"o",mec="white",mew=1.2,ms=9,color="#101e2a",zorder=3)
        ax.set_title(f"{label}     {lo:.2f} to {hi:.2f} µW", loc="left",fontsize=11)
        ax.set_yticks([])
        ax.xaxis.set_major_locator(MaxNLocator(7))
        ax.spines[["top","left","right"]].set_visible(False)
        ax.spines["bottom"].set_color("#77858b")
    axes[-1].set_xlabel("Transformer loss in µW  ·  Each load has its own scale")
    fig.text(.04,-.03,"Synthetic 1 kHz, 0.100 V RMS test. Bars show bounded measurement uncertainty. Dots show known copper loss.",
             fontsize=9,color="#33444a")
    fig.savefig(SIM/"return-winding-power-bounds.svg",bbox_inches="tight",metadata={"Date":None})
    plt.close(fig)


if __name__ == "__main__":
    main()
