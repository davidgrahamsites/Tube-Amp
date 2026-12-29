"""Draw accepted false-edge timing against the CB-430 command deadline."""

from pathlib import Path
import json

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D


def main():
    folder = Path(__file__).resolve().parents[1] / "results"
    data = json.loads((folder / "return-false-echo.json").read_text())
    plt.rcParams.update(
        {"svg.fonttype": "none", "svg.hashsalt": "renegade-cb430", "font.size": 10}
    )
    fig, ax = plt.subplots(figsize=(8.7, 3.45), layout="constrained")
    ax.axvspan(data["deadline_us"], 175, color="#f8edec")
    ax.axvline(data["deadline_us"], color="#963c36", ls="--")
    ax.text(
        data["deadline_us"] + 1,
        2.62,
        "100 µs command limit",
        ha="left",
        va="center",
        color="#86382f",
    )
    for group in data["case_groups"]:
        n = group["false_edges"]
        values = [group["worst_clock_spaced_us"], group["worst_near_expiry_us"]]
        if n == 0:
            ax.scatter(values[0], 0, c="#475561", s=62, zorder=3)
            ax.annotate(
                f"{values[0]:.2f}",
                (values[0], 0),
                xytext=(7, -3),
                textcoords="offset points",
            )
        else:
            ax.plot(values, [n, n], c="#adbec1", lw=2)
            for index, (value, marker, color) in enumerate(
                zip(values, ("o", "D"), ("#087571", "#aa502d"))
            ):
                ax.scatter(value, n, c=color, marker=marker, s=54, zorder=3)
                ax.annotate(
                    f"{value:.2f}",
                    (value, n),
                    xytext=(0, 8),
                    textcoords="offset points",
                    ha="center",
                    color=color,
                )
    ax.set(
        xlim=(42, 173),
        ylim=(-0.35, 2.9),
        yticks=[0, 1, 2],
        yticklabels=["Clock stops", "1 extra pulse", "2 extra pulses"],
        xlabel="Latest modeled mute request after the voltage threshold crossing (µs)",
    )
    ax.grid(axis="x", alpha=0.18)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    fig.legend(
        handles=[
            Line2D(
                [],
                [],
                ls="",
                marker="o",
                color="#087571",
                label="One clock period apart",
            ),
            Line2D(
                [],
                [],
                ls="",
                marker="D",
                color="#aa502d",
                label="Just before timer expiry",
            ),
        ],
        loc="outside lower center",
        ncol=2,
        frameon=False,
    )
    fig.savefig(folder / "return-false-echo.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
