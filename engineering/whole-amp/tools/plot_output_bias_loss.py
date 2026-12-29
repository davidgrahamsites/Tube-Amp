"""Plot the fault-to-command delay and the plate heating after primary shutdown."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SOURCE = Path(__file__).resolve().parents[1] / "simulation/output-bias-loss.json"
COLORS = {"C28 short":"#9f4329","D7 short":"#77529a","R40 open":"#286957"}


def main():
    data=json.loads(SOURCE.read_text())
    fig,(ax, thermal)=plt.subplots(2,1,figsize=(7.5,6.2),layout="constrained")
    mains=(108,120,132,198,220,242)
    for fault,color in COLORS.items():
        subset={r["mains_V"]:r for r in data["open"] if r["fault"]==fault}
        for direct,style in ((False,"-"),(True,"--")):
            crossing=[(subset[v]["first_bias_above_minus30_s"] if direct else
                       subset[v]["detectors"]["latest_command_s"]) for v in mains]
            values=[1000*(t-.8) if t is not None else float("nan") for t in crossing]
            # The two primary settings have different mains frequencies.
            for start in (0,3):
                ax.plot(range(start,start+3),values[start:start+3],color=color,ls=style,
                        marker="o" if not direct else "x",ms=4,
                        label=fault if start==0 and not direct else None)
    ax.set(xticks=range(6),xticklabels=mains,ylabel="Time to command (ms)",xlabel="Mains voltage (V)",
           title="Solid · current protection     Dashed · ideal −30 V bias trip")
    ax.legend(frameon=False,ncol=3,fontsize=9)
    rows=[r for r in data["closed"] if r["command_source"]=="ideal direct bias at −30 V"]
    case=max(rows,key=lambda r:max(v["maximum_100ms_W"] for n,v in r["tubes"].items() if n.startswith("plate")))
    select=[r for r in data["closed"] if (r["mains_V"],r["fault"])==(case["mains_V"],case["fault"])]
    for row in select:
        direct=row["command_source"].startswith("ideal")
        trace=row["trace"]
        x=trace["time_after_fault_ms"]
        y=[max(a,b) for a,b in zip(trace["plate_a"],trace["plate_b"])]
        color="#266692" if direct else "#a14928"
        label="Ideal bias trip" if direct else "Existing current protection"
        thermal.plot(x,y,lw=2,color=color,label=label)
        opened=(row["forced_command_s"]+.020-row["fault_at_s"])*1000
        thermal.axvline(opened,color=color,ls=":",lw=1)
    thermal.axhline(25,ls="--",color="#595959",label="25 W plate rating")
    thermal.set(xlabel="Time after fault (ms) · dotted lines mark primary opening",
                ylabel="100 ms mean plate power (W)",
                title=f'{case["fault"]} at {case["mains_V"]} V · hotter EL34',
                xlim=(0,min(1600,max(500,(max(r["forced_command_s"] for r in select)-.8)*1000+650))))
    thermal.legend(frameon=False,fontsize=8)
    for axis in (ax,thermal):axis.spines[["top","right"]].set_visible(False)
    matplotlib.rcParams["svg.hashsalt"]="CB436"
    fig.savefig(SOURCE.with_suffix(".svg"),metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    main()
