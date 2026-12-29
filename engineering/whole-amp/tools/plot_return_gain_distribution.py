"""Show where the voltage swing appears when the pedal-return gain follows the mixer."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import transforms

SIM = Path(__file__).resolve().parents[1] / "simulation"
NODES = [
    ("split", "Dry / spring split"),
    ("mix_out", "Low-voltage mixer"),
    ("post", "Ideal driver, before 90.09 kΩ"),
    ("v4_drive", "C19 input, after 90.09 kΩ"),
    ("pi_g1", "V4 grid 1, including DC bias"),
]


def main():
    data = json.loads((SIM / "return-gain-distribution.json").read_text())
    result, = [row for row in data["rows"] if row["source"] == "320 V, corner +1"
               and row["kind"] == "scaled_reference" and row["cycles"] == 96]
    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    fig.subplots_adjust(left=.315, right=.745, top=.73, bottom=.21)
    fig.text(.028, .92, "Moving gain after the mixer", fontsize=19, fontweight="bold", color="#153744")
    fig.text(.028, .846, "5 kHz clipped pedal signal  •  scaled reference  •  final cycle of a 96-cycle simulation",
             fontsize=10, color="#38555c")
    ax.set_xlim(-150, 150)
    ax.set_ylim(4.5, -.5)
    ax.set_xticks([-150, -100, -50, 0, 50, 100, 150])
    ax.set_yticks(range(len(NODES)), [label for _, label in NODES], fontsize=10)
    ax.set_xlabel("Voltage relative to circuit ground (V)", labelpad=9)
    ax.grid(axis="x", color="#dce4e3", zorder=0)
    ax.axvline(0, color="#798f94", lw=.9, zorder=1)
    ax.spines[["left", "top", "right"]].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=8)
    columns = transforms.blended_transform_factory(ax.transAxes, ax.transData)
    for x, text in ((1.16, "Min (V)"), (1.48, "Max (V)")):
        ax.text(x, -.62, text, transform=columns, ha="right", fontsize=10, fontweight="bold")
    for i, (node, _) in enumerate(NODES):
        record = result["nodes"][node]
        lo, hi = record["min"], record["max"]
        color = "#b24e23" if node == "post" else "#167b76"
        ax.plot([lo, hi], [i, i], lw=3, color=color, zorder=3, solid_capstyle="round")
        ax.scatter([lo, hi], [i, i], s=30, color=color, zorder=4)
        for x, value in ((1.16, lo), (1.48, hi)):
            ax.text(x, i, f"{value:+.2f}", va="center", ha="right", transform=columns,
                    fontsize=10, color=color, fontweight="bold" if node == "post" else "normal")
    driver = result["nodes"]["post"]
    swing = driver["max"] - driver["min"]
    fig.text(.028, .031, f"The ideal driver supplied {swing:.2f} V peak-to-peak at the source side of the series resistor.",
             fontsize=10, color="#38555c")
    fig.savefig(SIM / "return-gain-distribution.svg", metadata={"Date":None})
    plt.close(fig)


if __name__ == "__main__":
    main()
