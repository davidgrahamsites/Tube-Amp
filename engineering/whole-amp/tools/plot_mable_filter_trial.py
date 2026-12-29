"""Plot the loaded return gain differences from the Mable comparison receipt."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SIM = Path(__file__).resolve().parents[1] / "simulation"


def main():
    rows = json.loads((SIM/"mable-filter-trial.json").read_text())["rows"]
    fig, ax = plt.subplots(figsize=(8.4, 4.3), layout="constrained")
    ax.axhspan(-.5, .5, color="#dcefe4", label="±0.50 dB comparison band")
    series = (("one_stage", "One-stage filter", "#006157", "-"),
              ("passive", "Passive divider and capacitor", "#965418", "--"),
              ("two_stage", "Earlier two-stage filter", "#694f88", "-."))
    for key, label, color, style in series:
        freq, error = zip(*rows[key]["graph"])
        ax.semilogx(freq, error, style, color=color, lw=2.5, label=label)
    ax.axhline(0, color="#445568", linewidth=.65)
    ax.set(xlim=(43.65,20000), ylim=(-5,3), xlabel="Frequency (Hz)",
           ylabel="Change from original return (dB)",
           title="Effects return with the nominal Mable half winding")
    ax.set_xticks([50,100,300,1000,3000,5000,10000,20000],
                  ["50","100","300","1k","3k","5k","10k","20k"])
    ax.grid(axis="y", alpha=.25)
    ax.legend(loc="lower left", frameon=False, fontsize=9)
    fig.savefig(SIM/"mable-filter-trial.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
