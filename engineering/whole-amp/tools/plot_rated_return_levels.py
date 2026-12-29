"""Plot the effect of changing the return circuit at one fixed pickup signal."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


SIM = Path(__file__).resolve().parents[1] / "simulation"
NODES = {
    "jack_tip": "Return jack · J4",
    "fx_return": "Mixer input · JR1",
    "mix_out": "Mixer output",
    "pi_g1": "Phase-splitter input",
    "speaker": "8 Ω load",
}


def main():
    result = json.loads((SIM / "mable-rated-speaker.json").read_text())
    finest = max(case["steps_per_audio_cycle"] for case in result["runs"])
    waves = {
        case["design"]: case["last_four_mains_cycles"][-1]
        for case in result["runs"] if case["steps_per_audio_cycle"] == finest
    }
    changes = [100 * (waves["mable"][n]["fundamental_Vpk"] /
                      waves["reference"][n]["fundamental_Vpk"] - 1) for n in NODES]
    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "rated-return-cb504", "font.size": 12})
    fig, ax = plt.subplots(figsize=(8.5, 3.7), layout="constrained")
    fig.set_facecolor("#ffffff")
    ax.barh(list(NODES.values()), changes, color=["#53878b"] * 4 + ["#204952"], height=.54)
    ax.invert_yaxis()
    ax.set_xlim(-1.5, .10)
    ax.set_xticks([-1.5, -1.0, -.5, 0])
    ax.set_xlabel("Change in 1 kHz signal voltage (%)")
    ax.axvline(0, color="#384c50", linewidth=1.0)
    ax.spines[["top","right","left"]].set_visible(False)
    ax.grid(True, axis="x", alpha=.20)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    for y, value in enumerate(changes):
        ax.text(value-.03, y, f"{value:.2f}%", ha="right", va="center", color="#172527", fontsize=11)
    fig.savefig(SIM / "mable-rated-levels.svg", metadata={"Date": None,
                "Title": "Effect of the Mable return at the same clean guitar level",
                "Description": "Each bar compares the modelled 1 kHz voltage with the reference circuit at the same node. The same guitar input drives both circuits."})
    plt.close(fig)


if __name__ == "__main__":
    main()
