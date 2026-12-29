"""Compare direct loaded responses with the original return and its signed tolerance."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SIM = Path(__file__).resolve().parents[1] / "simulation"


def main():
    result = json.loads((SIM / "return-filter-redesign.json").read_text())
    original = result["original_loaded_control"]
    frequencies = np.array(original["frequency_Hz"])
    upper_cases = [r["direct_loaded_AC"]["high_20k_endpoint"] for r in result["rows"]]
    for case in upper_cases:
        np.testing.assert_array_equal(case["frequency_Hz"], frequencies)
    figure, axes = plt.subplots(2, 1, figsize=(8.6, 6.6), layout="constrained")
    colors = ("#007674", "#b14a20", "#56559a", "#8c463c")
    for ax in axes:
        ax.axhspan(-.5, .5, color="#abd9b7", alpha=.25)
        ax.axhline(.5, color="#34563e", ls=":", lw=1.4)
        ax.plot(frequencies, original["error_dB"], color="#222", ls="--", lw=1.8, label="Nominal 91 pF")
        for row, case, color, line in zip(result["rows"], upper_cases, colors, ("-", "-.", "--", ":")):
            ax.plot(frequencies, case["error_dB"], color=color, ls=line, lw=2,
                    label=f'{row["selected_pF"]:g} pF fitted')
        ax.set_ylabel("Gain relative to reference (dB)")
        ax.grid(alpha=.2)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_xscale("log")
    axes[0].set(xlim=(20, 20000), ylim=(-.55,.86), title="Full audio band")
    axes[0].legend(ncol=3, fontsize=8, frameon=False)
    axes[1].set(xlim=(16000,20000), ylim=(-.12,.83), xlabel="Pedal frequency (Hz)",
                title="Treble detail at the high-output drift condition")
    figure.suptitle("The fitted filters exceed the +0.5 dB limit near 20 kHz", fontsize=15, fontweight="bold")
    figure.savefig(SIM / "return-filter-redesign.svg", metadata={"Date":None})
    plt.close(figure)


if __name__ == "__main__":
    main()
