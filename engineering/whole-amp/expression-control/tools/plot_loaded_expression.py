"""Plot the nominal loaded wet levels at 1 kHz from the CB-450 transfer record."""
import json
from pathlib import Path
import matplotlib.pyplot as plt

RESULTS = Path(__file__).resolve().parents[1] / "results"


def main():
    d = json.loads((RESULTS/"loaded-expression-audio.json").read_text())
    i = d["frequencies_Hz"].index(1000)
    rows = [r for r in d["runs"] if r["source"] == "tank" and r["state"] == "active"]
    def volts(r):
        return abs(complex(*r["transfer_V_per_V"][i]["wet_ac"]))
    maximum = volts(next(r for r in rows if r["cell_target_V"] == 0))
    plt.rcParams.update({"font.size": 11, "svg.fonttype":"none"})
    fig, ax = plt.subplots(figsize=(8,4))
    for pot, shift, color in [(8000,-.19,"#1f7185"),(10000,0,"#ce8043"),(12000,.19,"#69548e")]:
        cases = [r for r in rows if r["analog_pedal"] and r["analog_pedal"]["state"]=="healthy"
                 and r["analog_pedal"]["pot_ohm"]==pot and "step_s" not in r["analog_pedal"]]
        cases.sort(key=lambda r:r["analog_pedal"]["position"])
        assert len(cases)==3
        values=[100*volts(r)/maximum for r in cases]
        bars = ax.bar([x+shift for x in range(3)],values,.18,label=f"{pot//1000} kΩ pedal",color=color)
        ax.bar_label(bars, fmt="%.1f", padding=2,fontsize=9)
    ax.set(ylabel="Wet output (% of full-wet command)",xticks=[0,1,2],
           xticklabels=["Heel","Electrical midpoint","Toe"],ylim=(0,112))
    ax.axhline(100,color="#4d5558",ls=":",lw=1)
    ax.legend(frameon=False, ncol=3,loc="upper center",bbox_to_anchor=(.5,1.17))
    ax.spines[["right","top"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(RESULTS/"loaded-expression-1khz.svg",metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    main()
