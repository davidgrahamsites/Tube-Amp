"""Plot the fixed-gain bridge responses and the native 5 kHz replay on one sheet."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np


def main():
    sim=Path(__file__).resolve().parents[1]/"simulation"
    rows=json.loads((sim/"return-bridge-waveform.json").read_text())["rows"]
    native=json.loads((sim/"return-overload-replay.json").read_text())
    refs=[np.asarray(r["wave_V"]["fx_return"]) for r in native["rows"]
          if r["rail_V"]==300 and r["steps"]==384 and r["scale"]==1]
    ref=np.array([w-w.mean() for w in refs])
    phase=np.arange(ref.shape[1])*1e6/(native["source"]["hz"]*ref.shape[1])
    plt.rcParams.update({"svg.fonttype":"none","svg.hashsalt":"Renegade-CB383","font.size":9})
    fig,(gain,replay)=plt.subplots(1,2,figsize=(9.4,3.25),layout="constrained")
    replay.fill_between(phase,ref.min(axis=0),ref.max(axis=0),color="#b7b7b7",label="Saved PA340 range")
    active=[r for r in rows if r["state"]=="active"]
    for r,color in zip(active,("#315b85","#95702d","#8b394a"),strict=True):
        hz=np.array([p["Hz"] for p in r["response"]])
        amplitude=np.array([abs(complex(*p["receiver_per_tip"])) for p in r["response"]])
        mid=amplitude[hz==1000].item()
        label=f'{r["leakage_low_uH"]:.0f} µH'
        gain.semilogx(hz,20*np.log10(amplitude/mid),color=color,label=label)
        replay.plot(phase,r["clipped_wave_V"],color=color,label=label)
    gain.set(xlabel="Frequency (Hz)",ylabel="Level relative to 1 kHz (dB)",title="Fixed-gain return",xlim=(20,100000))
    replay.set(xlabel="Time in one 5 kHz cycle (µs)",ylabel="JR1 relative to cycle mean (V)",title="Clipped pedal waveform",xlim=(0,200))
    gain.axhline(0,color="#687276",linewidth=.6)
    for ax in (gain,replay):
        ax.grid(visible=True,alpha=.24)
        ax.spines[["top","right"]].set_visible(False)
    gain.legend(title="Leakage at driven winding",frameon=False,fontsize=8)
    replay.legend(handles=[replay.collections[0]],frameon=False,fontsize=8,loc="upper right")
    fig.savefig(sim/"return-bridge-waveform.svg",metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    main()
