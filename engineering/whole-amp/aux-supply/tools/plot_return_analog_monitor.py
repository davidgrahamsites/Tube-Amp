"""Plot the regulator margin for two central-side isolated monitors."""

import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt


def main():
    source = (
        Path(__file__).resolve().parents[1] / "results" / "return-analog-monitor.json"
    )
    rows = json.loads(source.read_text())["power"]
    currents = sorted({round(1000 * r["extra_U5_A"]) for r in rows})
    points = [
        min(r["U5_min_V"] for r in rows if round(1000 * r["extra_U5_A"]) == ma)
        for ma in currents
    ]
    plt.rcParams.update(
        {"svg.fonttype": "none", "svg.hashsalt": "renegade-cb431", "font.size": 10}
    )
    fig, ax = plt.subplots(figsize=(7.6, 3.3), layout="constrained")
    ax.axvspan(6.25, 8.0, color="#faefec")
    ax.axvline(8.0, ls="--", color="#933f36", lw=1.8)
    ax.text(7.96, 2.55, "8.00 V required", ha="right", color="#833b33")
    ax.scatter(
        points, [0, 1, 2], color=["#13726b", "#9c4d32", "#9c4d32"], s=60, zorder=3
    )
    for i, v in enumerate(points):
        ax.annotate(f"{v:.3f} V", (v, i), xytext=(8, -3), textcoords="offset points")
    ax.set(
        xlim=(6.25, 8.75),
        ylim=(-0.38, 2.85),
        yticks=[0, 1, 2],
        yticklabels=[
            "Existing load",
            "Two monitors · typical",
            "Two monitors · maximum",
        ],
        xlabel="Lowest modeled voltage at U5 input (V)",
    )
    ax.grid(axis="x", alpha=0.18)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    fig.savefig(source.with_suffix(".svg"), metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
