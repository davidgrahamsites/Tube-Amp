"""Plot measured-part assumptions and direct switched results for the effects return."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["svg.hashsalt"] = "Renegade CB-441"
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

SIM = Path(__file__).resolve().parents[1] / "simulation"


def main():
    screen = json.loads((SIM / "return-filter-parts.json").read_text())
    direct = json.loads((SIM / "return-filter-fitted.json").read_text())
    lower, upper = screen["target_Vpk"]["20000"]
    fig, axes = plt.subplots(2, 1, figsize=(9.4, 6.6), layout="constrained")
    nominal = [r for r in screen["rows"] if r["cap_pF"] == [91, 0]]
    measured = [r for r in screen["rows"] if r["grade"] == "measured"]
    direct_rows = [r for r in direct["rows"] if r["Hz"] == 20000 and r["switched_max_step_ns"] == 5 and r["added_pF"] == 0]
    for ax, cases, description in zip(
        axes, (nominal, measured), ("91 pF feedback capacitor", "Five feedback values with capacitors selected to ±0.1% before drift"),
    ):
        ax.axvspan(lower, upper, facecolor="#b7d8bb", alpha=.85)
        labels = []
        for i, row in enumerate(cases):
            low, high = row["endpoint_Vpk"][2]
            ax.plot([low, high], [i, i], color="#31657f", linewidth=2.4, marker="|", markersize=11)
            if ax is axes[0]:
                labels.append({"ordinary":"Ordinary", "precision":"Precision", "measured":"Selected to ±0.1%"}[row["grade"]])
                name = "ordinary 91 pF" if row["grade"] == "ordinary" else None
            else:
                labels.append(f"{sum(row['cap_pF']):g} pF")
                name = "candidate" if row["cap_pF"] == direct["candidate_cap_pF"] else None
            actual = [r["switched"]["fundamental_Vpk"] for r in direct_rows if r["assembly"] == name]
            ax.scatter(actual, [i] * len(actual), s=46, facecolor="#973e22", edgecolor="white", linewidth=.7, zorder=3)
        ax.set_yticks(range(len(cases)), labels)
        ax.set_ylim(len(cases) - .45, -.55)
        ax.set_title(description, fontsize=12, loc="left", fontweight="bold", pad=9)
        ax.set_xlabel("20 kHz fundamental at JR1 (V peak)")
        ax.grid(axis="x", alpha=.22)
        ax.spines[["right", "top", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    handles = [
        Patch(color="#b7d8bb", label=f"Required range  {lower:.2f}–{upper:.2f} V"),
        Line2D([0], [0], color="#31657f", linewidth=2.4, label="Calculated endpoints"),
        Line2D([0], [0], marker="o", color="#973e22", linestyle="", label="Direct switching simulation"),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=3, frameon=False, fontsize=9)
    fig.suptitle("How component variation changes the pedal return", x=.02, ha="left", fontweight="bold", fontsize=16)
    fig.savefig(SIM / "return-filter-parts.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
