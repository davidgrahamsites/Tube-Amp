"""Plot the simulated difference at the loudspeaker for CB-471."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RESULTS = Path(__file__).resolve().parents[1]/"results"


def main():
    base = json.loads((RESULTS/"loaded-expression-audio.json").read_bytes())
    new = json.loads((RESULTS/"expression-output-resistor.json").read_bytes())
    f = np.array(new["frequencies_Hz"])
    points = []
    for a,b in zip(base["runs"],new["rows"],strict=True):
        assert (a["state"],a["source"],a["cell_target_V"],a["analog_pedal"]) == (b["state"],b["source"],b["target_V"],b["analog_pedal"])
        old_ampl = np.abs([complex(*i["speaker"]) for i in a["transfer_V_per_V"]])
        new_ampl = np.abs([complex(*i["speaker"]) for i in b["transfer_560_V_per_V"]])
        points.append((a["state"], a["source"], old_ampl, new_ampl))
    assert len(points)==92
    fig, (left,right) = plt.subplots(1,2,figsize=(10.3,4.1),layout="constrained")
    palette = {"pedal":"#177879", "tank":"#ae4c27"}
    for src, label in (("tank","Spring signal"),("pedal","Dry signal")):
        ratios = [20*np.log10(n/o) for s,which,o,n in points if s=="active" and which==src]
        ratios = np.array(ratios)
        left.plot(f, ratios.mean(axis=0)*1000,marker="o",c=palette[src],label=label)
        left.fill_between(f, ratios.min(axis=0)*1000,ratios.max(axis=0)*1000,color=palette[src],alpha=.2)
    pool=[(o,n) for s,which,o,n in points if s=="muted" and which=="tank"]
    for i,label,col in ((0,"100 Ω", "#787a80"),(1,"560 Ω",palette["tank"])):
        right.plot(f, np.max([p[i] for p in pool],axis=0)*1e9,marker="o",c=col,label=label)
    left.axhline(0,color="#555",linestyle=":",linewidth=.7)
    left.set(title="Reverb on",ylabel="Speaker gain change (0.001 dB)",ylim=(-9,2.3))
    right.set(title="Reverb off",ylabel="Max. spring leakage (nV/V at speaker)",ylim=(-4,115))
    for ax in (left,right):
        ax.set_xscale("log")
        ax.set_xticks([20,80,440,1000,5000,20000], ["20","80","440","1k","5k","20k"])
        ax.set_xlabel("Electrical input frequency (Hz)")
        ax.grid(axis="y",color="#d6d8d6",linewidth=.7)
        ax.spines[["top","right"]].set_visible(False)
        ax.legend(frameon=False,loc="best")
    fig.savefig(RESULTS/"expression-output-resistor.svg",format="svg",metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    main()
