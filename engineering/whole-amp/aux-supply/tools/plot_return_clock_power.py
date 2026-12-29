"""Compare the lowest upstream U4 regulator input with its required 13 V."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parents[1] / "results" / "return-clock-power.json"


def main():
    fig, ax = plt.subplots(figsize=(6.8, 3.1), layout="constrained")
    for file, label, offset, marker, color in (
        (BASE, "From U5", -.13, "s", "#af4f26"),
        (BASE.with_name("return-raw-clock.json"), "From raw supply", .13, "o", "#176456"),
    ):
        groups = json.loads(file.read_text())["rows"]
        for position, group in enumerate(("playing", "empty")):
            voltage = min(r["U4_min_V"] for r in groups[group])
            x = position + offset
            ax.scatter(x, voltage, s=55, marker=marker, color=color,
                       label=label if position == 0 else None, zorder=3)
            ax.annotate(f"{voltage:.3f} V", (x, voltage), xytext=(0, 9),
                        textcoords="offset points", ha="center", color=color, fontsize=9)
    ax.axhline(13, color="#56606a", linestyle="--", linewidth=1, label="13 V minimum")
    ax.set_xticks([0, 1], ["Playing", "Both capacitors charging"])
    ax.set_ylabel("Lowest U4 input (V)")
    ax.set(xlim=(-.48,1.48), ylim=(12.915,13.125))
    ax.spines[["right","top"]].set_visible(False)
    ax.legend(frameon=False, fontsize=9, ncol=3, loc="upper center",
              bbox_to_anchor=(.5,1.21))
    matplotlib.rcParams["svg.hashsalt"]="CB432"
    fig.savefig(BASE.with_suffix(".svg"), metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
