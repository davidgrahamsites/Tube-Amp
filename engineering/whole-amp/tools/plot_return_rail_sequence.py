"""Plot four saved shutdown readings for the two passive reserve trials."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

SIM = Path(__file__).resolve().parents[1] / "simulation"


def main():
    rows = json.loads((SIM / "return-rail-sequence.json").read_text())["faults"]
    plt.rcParams.update({"font.size": 10, "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), gridspec_kw={"width_ratios": [1.2, 1]})
    cases = [("lower", 1000, "Lower rail, 1,000 µF", "#176b82", "o"),
             ("dual", 470, "Both rails, 470 µF each", "#953e1f", "s")]
    handles = []
    for design, cap, label, color, marker in cases:
        row, = [r for r in rows if r["design"] == design and r["fault"] == "all_local_feeds"
                and r["fall_us"] == 8 and r["aux_lag_ms"] == 0 and r["cap_uF"] == cap]
        samples = row["node_samples_V"]
        times = sorted(float(t) for t in samples["chiprail8"] if float(t) >= 0.175)
        readings = {float(t): v - samples["local_neg"][t] for t, v in samples["chiprail8"].items()}
        for ax, select in zip(axes, (times, [t for t in times if t >= 2])):
            ax.scatter([t - 0.001 for t in select], [readings[t] for t in select],
                       marker=marker, s=55, facecolors="none", edgecolors=color, linewidths=1.7,
                       zorder=3)
        handles.append(Line2D([], [], color=color, marker=marker, markerfacecolor="none",
                              linestyle="none", markersize=7, label=label))
    for ax in axes:
        ax.axhline(0, color="#262d33", linewidth=1.2)
        ax.set_xlabel("Time after loss of power (s)")
        ax.grid(axis="y", alpha=.22)
        ax.spines[["right", "top"]].set_visible(False)
    axes[0].set(xlim=(-.05, 5.2), ylim=(-1.4,15.5), ylabel="Positive rail minus negative rail (V)",
                title="Stored charge delays the reversal")
    axes[1].set(xlim=(1.6, 5.3), ylim=(-.64,.12), ylabel="Same rail difference (V)",
                title="Readings near zero")
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .015), ncol=2, frameon=False)
    fig.subplots_adjust(left=.095, right=.98, bottom=.26, top=.90, wspace=.36)
    fig.savefig(SIM / "return-rail-sequence.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
