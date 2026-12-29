"""Show what the forward catalog test resolves and what the reverse fixture can resolve."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from check_return_winding_forward import forward

SIM = Path(__file__).resolve().parents[1] / "simulation"


def main():
    result=json.loads((SIM/"return-winding-forward.json").read_text())
    figure, axes=plt.subplots(3, 1, figsize=(9,8), layout="constrained",
                             gridspec_kw={"height_ratios":[1.45,1,1]})
    freq=np.geomspace(20,50000,513)
    pair=result["rows"][:2]
    phases=np.array([[np.angle(forward(f,r["parts"]),deg=True) for f in freq] for r in pair])
    np.testing.assert_allclose(phases[0],phases[1],rtol=0,atol=1e-10)
    a=axes[0]
    a.semilogx(freq,phases[0],color="#254d68",lw=2,label="Both forward-test models")
    a.scatter([20,20000],result["phase_readings_deg"],s=33,color="#ad5230",
              zorder=3,label="Approximate readings from Hammond’s graph")
    a.set(xlim=(17,55000),ylabel="Output phase (degrees)",xlabel="Frequency (Hz)",
          title="Forward test with an 8 kΩ source and a 16 Ω load")
    a.legend(fontsize=9,frameon=False)
    fits=[x for x in result["conditioned_on_1k_open"] if x["forward_20k_phase_deg"]==-4]
    labels=["Series inductance","Shunt capacitance"]
    colors=["#096e70","#aa4a25"]
    b=axes[1]
    for i,(row,color) in enumerate(zip(fits,colors)):
        low,high=row["required_command_Vpk"]
        b.plot([low,high],[i,i],color=color,lw=5,marker="|",ms=13)
        b.text(high+.035,i,f"{low:.2f}–{high:.2f} V",va="center",fontsize=9)
    b.set(xlim=(.85,2.65),ylim=(1.6,-.6),xlabel="Required differential bridge command (V peak)",
          title="Reverse into the tube mixer at 20 kHz · fits constrained by the 1 kHz open winding")
    b.set_yticks([0,1],labels)
    c=axes[2]
    for i,(row,color) in enumerate(zip(fits,colors)):
        val=row["bench_transfer_20k"]["heavy"]["phase_deg"]
        c.scatter(val,i,color=color,s=42)
        c.text(val+.5,i,f"{val:.2f}°",va="center",fontsize=9)
    c.set(xlim=(-25,6),ylim=(1.6,-.6),xlabel="Blue–brown relative to white–black (degrees)",
          title="A 2.74 kΩ bench load exposes the difference in phase at 20 kHz")
    c.set_yticks([0,1],labels)
    for axis in axes:
        axis.grid(alpha=.22)
        axis.spines[["top","right"]].set_visible(False)
    figure.suptitle("One published response can imply different return voltages",
                    x=.04,ha="left",fontsize=15,fontweight="bold")
    figure.savefig(SIM/"return-winding-forward.svg",metadata={"Date":None})
    plt.close(figure)


if __name__=="__main__":
    main()
