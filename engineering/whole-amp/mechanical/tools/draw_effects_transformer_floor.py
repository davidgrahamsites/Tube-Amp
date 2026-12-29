"""Draw the front floor row as seen from the back of the cabinet."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, Rectangle

REVIEW = Path(__file__).resolve().parents[1] / "review"


def main():
    data = json.loads((REVIEW / "effects-transformer-floor.json").read_text())
    example = max((row for row in data["cases"] if row["body_clears"]),key=lambda row:row["best_equal_gap_mm"])
    fig, ax = plt.subplots(figsize=(9.2,5.3))
    fig.subplots_adjust(left=0.085,right=0.985,bottom=0.15,top=0.95)
    ax.set_aspect("equal")
    ax.set_xlim(0,468)
    ax.set_ylim(0,242)
    ax.set_xlabel("Across the cabinet from the left, rear view (mm)")
    ax.set_ylabel("Height from the drawing datum (mm)")
    for r,color,style in zip(data["speakers_radius_mm"],["#12674d","#6c727b"],["-","--"]):
        ax.add_patch(Circle(data["speaker_axis_xz_mm"],r,fill=False,linewidth=2.0,color=color,linestyle=style))
    def box(b,color,label,txt="#fff",hatch=None):
        x,z,w,h=b
        ax.add_patch(Rectangle((x,z),w,h,facecolor=color,edgecolor="#283941",linewidth=1,hatch=hatch))
        ax.text(x+w/2,z+h/2,label,ha="center",va="center",fontsize=8.5,color=txt)
    box(data["mains_box_xzwh_mm"],"#3d5661","372JX\nmains")
    box([example["left_edge_mm"],data["trial_yz_mm"][1],example["width_mm"],data["body_mm"][2]],"#9a4b19","1608A\nreturn")
    x,z,w,h=data["tank_box_xzwh_mm"]
    box([data["cable_strip_left_x_mm"],z,x-data["cable_strip_left_x_mm"],h],"#ece8df","Cable\nspace","#333")
    box([x,z,w,h],"#576657","Tank")
    ax.text(255,170,"Ragin Cajun",ha="center",color="#12674d",fontsize=12)
    ax.annotate("12-inch reference",xy=(275,35.9),xytext=(236,13),fontsize=9,color="#52575d",
                arrowprops={"arrowstyle":"-","color":"#52575d"})
    left, bottom = example["left_edge_mm"], data["trial_yz_mm"][1]
    right, top = left + example["width_mm"], bottom + data["body_mm"][2]
    cx, cz = data["speaker_axis_xz_mm"]
    distance = ((right-cx)**2 + (top-cz)**2)**0.5
    scale = data["speakers_radius_mm"][0] / distance
    ax.plot([right,cx + (right-cx)*scale],[top,cz + (top-cz)*scale],color="#bc5830",linewidth=2.2)
    ax.plot([data["mains_right_x_mm"],left],[top,top],color="#bc5830",linewidth=2.2)
    ax.annotate(f'{example["best_equal_gap_mm"]:.2f} mm to each outline',xy=(left-2,top+1),xytext=(8,196),fontsize=10,color="#703411",
                arrowprops={"arrowstyle":"->","color":"#703411"})
    ax.set_title("Lower cabinet · parts in the front floor row",fontsize=13,weight="bold",loc="left",pad=9)
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(axis="y",color="#d4dbd8",linewidth=0.5)
    ax.set_axisbelow(True)
    with matplotlib.rc_context({"svg.fonttype":"none","svg.hashsalt":"renegade-cb460"}):
        fig.savefig(REVIEW/"effects-transformer-floor.svg",metadata={"Date":None})
    plt.close(fig)


if __name__ == "__main__":
    main()
