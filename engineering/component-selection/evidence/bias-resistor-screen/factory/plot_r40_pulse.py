"""Show the first 60 ms after startup or a bias-supply fault."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RUNS = Path(__file__).resolve().parents[1] / "runs"


def main():
    data = json.loads((RUNS / "r40-pulse.json").read_text())
    fig, axes = plt.subplots(3, 1, figsize=(7.6, 5.3), sharex=True, sharey=True, layout="constrained")
    for ax, (fault, title) in zip(axes, (("healthy","Turn on with empty capacitors"),
                                         ("C28 short","Reservoir capacitor C28 shorts"),
                                         ("D7 short","Rectifier D7 shorts after charging"))):
        case = data["limiting_traces"][fault]
        trace = case["trace"]
        ax.plot(trace["t_ms"], trace["power_W"], c="#244c77", lw=1.8)
        ax.axhline(10*(275-100)/(275-70), c="#a04d20", ls="--", lw=1,
                   label="10 W candidate at 100 °C · 8.54 W")
        ax.set_title(f"{title}   ·   {case['row']['peak_W']:.2f} W peak", fontsize=10, loc="left")
        ax.set(ylim=(0,26), yticks=[0,10,20], xlim=(0,60))
        ax.spines[["top","right"]].set_visible(False)
    axes[0].legend(loc="upper right", frameon=False, fontsize=8)
    axes[-1].set_xlabel("Time from switching event (ms)")
    fig.supylabel("Instantaneous R40 power (W)")
    matplotlib.rcParams["svg.hashsalt"] = "CB435"
    fig.savefig(RUNS/"r40-pulse.svg", metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    main()
