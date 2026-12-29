"""CB-444. Draw the tested protection arrangement and plot its measured voltage margins."""
from pathlib import Path
import json
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SIM = Path(__file__).resolve().parents[1] / "simulation"


def schematic():
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 990 352", role="img")
    ET.SubElement(svg,"title").text = "Direct effects return, simplified fault protection"
    ET.SubElement(svg,"desc").text = ("Positive blocking diode and local capacitor feed the PA340. Both transfer contacts can "
        "disconnect the live feedback and input branches and connect the input pins to a rail-derived reference.")
    ET.SubElement(svg,"rect",width="990",height="352",fill="#000")
    def text(x,y,words,size=15,color="#f2f5f6",bold=False):
        el=ET.SubElement(svg,"text",x=str(x),y=str(y),fill=color,
                         attrib={"font-family":"Helvetica,Arial,sans-serif","font-size":str(size),"font-weight":"650" if bold else "400"})
        el.text=words
    def line(x1,y1,x2,y2,color="#78dddd"):
        ET.SubElement(svg,"path",d=f"M{x1} {y1}L{x2} {y2}",stroke=color,fill="none",attrib={"stroke-width":"2"})
    def node(x,y):
        ET.SubElement(svg,"circle",cx=str(x),cy=str(y),r="3.5",fill="#78dddd")
    def box(x,y,w,h):
        ET.SubElement(svg,"rect",x=str(x),y=str(y),width=str(w),height=str(h),fill="#000",stroke="#d8a8ff",attrib={"stroke-width":"2"})
    def cap(x,y,yt,yb):
        line(x,yt,x,y-4); line(x-9,y-4,x+9,y-4); line(x-9,y+4,x+9,y+4); line(x,y+4,x,yb)
    text(22,31,"Direct pedal return · protection under test",20,bold=True)
    text(22,75,"Local HV feed"); line(120,70,149,70)
    ET.SubElement(svg,"path",d="M149 61L165 70L149 79Z",fill="#ffe69b")
    line(167,59,167,81,"#ffe69b"); line(168,70,854,70); text(135,49,"US1G",14,"#ffe69b")
    node(207,70); cap(207,102,70,128); line(192,128,222,128);line(198,133,216,133);line(203,138,211,138)
    text(225,111,"1 µF",15,"#ffe69b"); text(776,57,"PA+",16,"#ffe69b",True)
    node(476,70); node(544,70)
    for mid in (102,197):
        line(476,70 if mid==102 else 150,476,mid-11)
        box(470,mid-11,12,22);line(476,mid+11,476,150 if mid==102 else 239)
    cap(544,102,70,150); cap(544,197,150,239)
    line(476,150,610,150);node(476,150);node(544,150);text(404,108,"250 kΩ");text(404,204,"250 kΩ")
    text(555,108,"4.7 nF");text(555,204,"4.7 nF"); text(619,153,"Mute reference",14,"#ffe69b")
    line(610,150,610,252);line(476,239,544,239);line(457,239,476,239);text(414,244,"PA−",14,"#ffe69b",True)
    box(459,252,237,51);text(487,273,"Two transfer contacts",16,bold=True);text(480,292,"Play inputs or mute reference",14)
    line(26,263,459,263);line(26,290,459,290)
    text(26,257,"From the pedal buffer and coupling capacitor");text(26,284,"From PA output through the gain/feedback network")
    line(696,264,793,264);line(696,290,793,290);box(793,206,125,96)
    text(812,236,"PA340",19,bold=True);text(804,269,"+ input",15);text(804,294,"− input",15)
    line(854,70,854,206);line(854,302,854,321);line(264,321,854,321)
    text(24,325,"4.3 V negative-source reserve");text(772,343,"PA−",16,"#ffe69b",True)
    text(28,168,"The 80 µF lower reserve, input clamps,",14,"#b4c3cb");text(28,188,"receiver shunts and supervisor are",14,"#b4c3cb")
    text(28,208,"represented in the simulation.",14,"#b4c3cb")
    (SIM/"return-direct-isolation-schematic.svg").write_text(ET.tostring(svg,encoding="unicode")+"\n")


def plot(record):
    rows=record["rows"]
    def choose(site, stop=8, skew=0, sign=1, diode=False):
        return next(r for r in rows if (r["fault"],r["reference"],r["stop_ms"],r["reference_skew"],
            r["old_feedback_resistor_corner"],r.get("reverse_supply_diode",False))==(site,"midrail",stop,skew,sign,diode))
    original=next(r for r in record["controls"] if r["fault"]=="pin")
    data=[("Archived transfer · PA+ to ground",original["lower_CM_margin_V"]),
          ("Midpoint · PA+ to ground",choose("pin")["common_mode_lower_margin_V"]["value_V"]),
          ("Opposed tolerances · PA+ to ground",choose("pin",skew=-1,sign=-1)["common_mode_lower_margin_V"]["value_V"]),
          ("Midpoint · imposed pin-to-pin short",choose("pin_to_reserve")["common_mode_lower_margin_V"]["value_V"]),
          ("Midpoint · 0.1 Ω pin-to-pin short",choose("resistive_short_reserve")["common_mode_lower_margin_V"]["value_V"])]
    plt.rcParams.update({"font.family":"DejaVu Sans","svg.fonttype":"none","font.size":10,"axes.spines.top":False,
                         "axes.spines.right":False,"axes.spines.left":False})
    fig,(ax,bx)=plt.subplots(2,1,figsize=(9.7,5.6),gridspec_kw={"height_ratios":[1.6,1]},layout="constrained")
    for a in (ax,bx):
        a.grid(axis="x",alpha=.18);a.tick_params(axis="y",length=0,pad=5);a.set_axisbelow(True)
        a.axvline(0,color="#202830",lw=1.2,zorder=0)
    for i,(_,v) in enumerate(data):
        col="#a54027" if v<0 else "#007c73"
        ax.hlines(i,0,v,color=col,lw=3);ax.plot(v,i,"o",color=col)
        ax.annotate(f"{v:+.3f} V",(v,i),xytext=(7 if v>=0 else -7,0),textcoords="offset points",
                    va="center",ha="left" if v>=0 else "right",fontsize=9,color=col)
    ax.set(yticks=range(len(data)),yticklabels=[k for k,_ in data],ylim=(4.6,-.65),xlim=(-1.63,2.18),
           xlabel="Minimum input common-mode voltage above PA− (V)")
    ax.set_title("Does the input stay above the lower supply pin?",loc="left",fontweight="bold")
    groups=[("Both upstream supplies lost","shared_both"),("PA+ grounded, auxiliary supply lost","pin_both")]
    for j,(_,site) in enumerate(groups):
        for d,dy,col in ((False,-.14,"#385e80"),(True,.14,"#9f5725")):
            v=choose(site,175,diode=d)["span_V"][0]
            bx.hlines(j+dy,0,v,color=col,lw=3.8);bx.plot(v,j+dy,"o",ms=4,color=col)
            bx.annotate(f"{v:.3f} V",(v,j+dy),xytext=(-6,0),textcoords="offset points",ha="right",va="center",fontsize=9,color=col)
            if j==0:bx.plot([],[],lw=3,color=col,label="With reverse US1G" if d else "Midpoint circuit alone")
    bx.set(yticks=[0,1],yticklabels=[g[0] for g in groups],ylim=(1.55,-.72),xlim=(-.74,.05),
           xlabel="Minimum supply span, PA+ minus PA−, within 175 ms (V)")
    bx.legend(loc="upper left",bbox_to_anchor=(0.01,1.04),ncol=2,fontsize=8,frameon=False)
    bx.set_title("Does the positive supply stay above the negative supply?",loc="left",fontweight="bold",pad=23)
    fig.savefig(SIM/"return-direct-isolation.svg",format="svg",metadata={"Date":None})
    plt.close(fig)


if __name__=="__main__":
    schematic()
    plot(json.loads((SIM/"return-direct-isolation.json").read_text()))
