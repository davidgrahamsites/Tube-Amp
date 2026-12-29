"""Render the matched load voltages recorded in the sustained-note restart trial."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt


def main():
    simulation = Path(__file__).resolve().parents[1] / "simulation"
    waves = json.loads((simulation / "return-playing-restart.json").read_text())["figure"]
    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "renegade-cb423", "font.size": 10})
    figure, axes = plt.subplots(1, 2, figsize=(9, 3.3), sharey=True, layout="constrained")
    for axis, (phase, title) in zip(axes, [("negative_crest", "Restore at negative crest"),
                                           ("rising_zero", "Restore at rising zero")], strict=True):
        data = waves[phase]
        axis.plot(data["time_ms"], data["restored_V"], color="#a03e30", label="Restored", linewidth=2)
        axis.plot(data["time_ms"], data["continuous_V"], color="#164969", label="Uninterrupted",
                  linestyle="--", linewidth=1.5)
        axis.axvline(0, color="#484848", linewidth=.8)
        axis.set(title=title, xlabel="Time from bridge release (ms)", xlim=(-.5, 4.5))
        axis.grid(alpha=.22)
        axis.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Voltage across 8 Ω (V)")
    axes[1].legend(frameon=False, loc="lower right", fontsize=8)
    figure.savefig(simulation / "return-playing-restart.svg", metadata={"Date": None})
    plt.close(figure)


if __name__ == "__main__":
    main()
