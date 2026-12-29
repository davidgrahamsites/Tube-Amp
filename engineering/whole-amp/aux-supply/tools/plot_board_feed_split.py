"""Draw the CB-483 comparison from the recorded short-circuit cases."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS = Path(__file__).resolve().parents[1] / "results"


def main():
    data = json.loads((RESULTS / "board-feed-split.json").read_bytes())
    labels = ["Both resistors intact", "R801 shorted", "R802 shorted"]
    keys = ["intact", "R801_short", "R802_short"]
    with plt.rc_context({"svg.fonttype": "none", "svg.hashsalt": "renegade-cb483"}):
        fig, ax = plt.subplots(figsize=(7.2, 3.8), layout="constrained")
        for group, offset, color in zip(data["groups"], (-.18,.18), ("#0b6272","#ae5125"), strict=True):
            readings = [group["by_state"][key]["peak_before_limit_A"] for key in keys]
            parts = " + ".join(f"{r:g} Ω" for r in group["pair_ohm"])
            bars = ax.barh([i+offset for i in range(3)], readings, height=.32,
                           label=parts, color=color)
            ax.bar_label(bars, labels=[f" {v:.2f}" for v in readings], fontsize=9)
        ax.set(yticks=range(3), yticklabels=labels, xlim=(0,20.5),
               xlabel="Initial feed current in the model (A)", title="A short across R801 leaves 1.6 Ω in the original feed")
        ax.invert_yaxis()
        ax.legend(loc="lower right",frameon=False)
        ax.spines[["right","top"]].set_visible(False)
        fig.savefig(RESULTS/"board-feed-split.svg", metadata={"Date":None})
        plt.close(fig)


if __name__ == "__main__":
    main()
