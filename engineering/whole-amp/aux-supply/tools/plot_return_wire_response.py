"""Plot the two independent control-wire breaks at the 50 pF endpoint."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SOURCE = Path(__file__).resolve().parents[1] / "results/return-wire-response.json"


def main():
    data = json.loads(SOURCE.read_text())
    fig, ax = plt.subplots(figsize=(7.2, 3.8), layout="constrained")
    configurations = list(data["paths"])
    labels = ["Original", "Detector resistor changed", "All five resistors changed"]
    for fault, offset, color, label in (
        ("one AND input", .17, "#24559a", "A · individual input"),
        ("status output", -.17, "#b45125", "B · combined signal"),
    ):
        delays = []
        for name in configurations:
            [row] = [r for r in data["paths"][name] if r["break_at"] == fault
                     and r["sense_pF"] == 50 and r["pad_pF"] in (None, 50)]
            delays.append(row["total_estimated_us"])
        bars = ax.barh([i+offset for i in range(3)], delays, height=.30, color=color, label=label)
        ax.bar_label(bars, fmt="%.2f", padding=3, fontsize=9)
    ax.axvline(data["remaining_two_edge_us"], color="#474747", ls="--", lw=1.4,
               label="16.88 µs left after two extra clock pulses")
    ax.set(yticks=range(3), yticklabels=labels, xlabel="Time to remove permission (µs)",
           title="Broken wire with 50 pF at the detector", xlim=(0, 59))
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper left", bbox_to_anchor=(0, -.22), fontsize=8, frameon=False, ncol=2)
    matplotlib.rcParams["svg.hashsalt"] = "CB434"
    fig.savefig(SOURCE.with_suffix(".svg"), metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
