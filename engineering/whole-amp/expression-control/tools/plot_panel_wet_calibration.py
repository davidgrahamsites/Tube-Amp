"""Draw the paired full-toe response at R616 = 560 ohms."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RESULTS=Path(__file__).resolve().parents[1]/"results"


def main():
    record=json.loads((RESULTS/"panel-wet-calibration.json").read_bytes())
    f, original, adjusted=np.array(record["curve"]).T
    fig,ax=plt.subplots(figsize=(8.6,4.3),layout="constrained")
    ax.axvspan(40,5000,facecolor="#e8f1ed")
    ax.plot(f,original,color="#aa522e",ls="--",label="Original 215 kΩ")
    ax.plot(f,adjusted,color="#116965",lw=2,label="Adjusted full toe")
    ax.axhline(0,color="#373b39",lw=.8)
    ax.scatter([1000],[adjusted[np.where(f==1000)[0][0]]],s=42,zorder=4,color="#116965")
    ax.set(xscale="log",xlim=(40,20000),xlabel="Electrical tank pickup input (Hz)",ylabel="Speaker level relative to the old full panel (dB)")
    ax.set_xticks([40,80,440,1000,5000,10000,20000],["40","80","440","1k","5k","10k","20k"])
    ax.grid(axis="y",color="#d5d8d5",lw=.6)
    ax.spines[["top","right"]].set_visible(False)
    ax.legend(frameon=False)
    fig.savefig(RESULTS/"panel-wet-calibration.svg",format="svg",metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    main()
