"""Plot the recorded direct-input guitar partials near 16 kHz."""
import argparse
import io
import json
from pathlib import Path
import wave

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from check_guitar_16khz_recordings import BIN, FS, MEMBERS, N, STARTS, db, get_member, peak, spectrum

SIM = Path(__file__).resolve().parents[1] / "simulation"


def main(cache):
    receipt = json.loads((SIM / "guitar-16khz-recordings.json").read_text())
    fig, axes = plt.subplots(2, 1, figsize=(8.6, 5.0), sharex=True, sharey=True)
    fig.subplots_adjust(left=.11,right=.97,top=.77,bottom=.16,hspace=.60)
    fig.text(.045,.93,"Electric-guitar pickup signal near 16 kHz",fontsize=18,color="#173642",weight="bold")
    fig.text(.045,.865,"0 dB is the strongest partial below 5 kHz in the same early window.",fontsize=10,color="#40565e")
    freq_khz = np.arange(N//2+1)*BIN/1000
    band = (freq_khz>=15)&(freq_khz<=17)
    for ax, member, row in zip(axes, MEMBERS[:2], receipt["rows"][:2], strict=True):
        with wave.open(io.BytesIO(get_member(member,cache)),"rb") as wav:
            bits=np.frombuffer(wav.readframes(wav.getnframes()),np.uint8).reshape(-1,3).astype(np.int32)
        data=(bits[:,0]+(bits[:,1]<<8)+(bits[:,2]<<16))^0x800000
        samples=(data-0x800000)/2**23
        onset=round(FS*STARTS[0]);early=spectrum(samples[onset:onset+N]);late=spectrum(samples[-2*N:-N])
        major=1+np.argmax(early[1:round(5000/BIN)])
        _,ref=peak(early,major)
        ax.plot(freq_khz[band], db(late[band]/ref), color="#94a3a6", lw=.95,label="Late in the same note")
        ax.plot(freq_khz[band], db(early[band]/ref), color="#146d6d", lw=1.4,label="15–100 ms after file start")
        strongest=min((line for line in row["frames"][0]["lines"] if line["order"] in row["detected_in_both_windows"]),
                      key=lambda line:abs(line["observed_Hz"]-16000))
        x=strongest["observed_Hz"]/1000;y=-strongest["below_strongest_partial_dB"]
        ax.scatter(x,y,s=26,c="#a54a25",zorder=3)
        ax.annotate(f"{x:.3f} kHz  ·  {y:.1f} dB",(x,y),xytext=(10,1),textcoords="offset points",
                    va="bottom",fontsize=9,color="#853715",weight="bold")
        number=member[0].split("ordinario_")[-1].split("_")[0]
        f0 = row["frames"][0]["lower_frequency_fit"][0]
        ax.set_title(f"Bridge pickup  ·  {f0:.0f} Hz note  ·  take {number}",loc="left",fontsize=10.5,pad=5)
        ax.spines[["top","right"]].set_visible(False)
        ax.set_yticks([-120,-105,-90,-75])
        ax.set_ylim(-128,-72)
        ax.grid(axis="y",alpha=.2)
    axes[0].legend(loc="lower left",ncol=2,frameon=True,facecolor="white",framealpha=.92,fontsize=8)
    axes[1].set_xlim(15,17)
    axes[1].set_xlabel("Frequency (kHz)")
    fig.text(.024,.48,"Relative level (dB)",ha="center",va="center",rotation=90,fontsize=10)
    fig.text(.045,.03,"Fiorini, Brochec, Borg & Pasini, EG-IPT (2025)  ·  96 kHz direct input  ·  8,192-sample Hann window",
             fontsize=8.8,color="#40565e")
    fig.savefig(SIM/"guitar-upper-partials.svg",metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,required=True)
    main(p.parse_args().cache)
