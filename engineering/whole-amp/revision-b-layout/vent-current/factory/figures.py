"""Draw the two vent clearances and the signed 1 mA split plate path from frozen records."""
from collections import defaultdict
from html import escape
from math import sqrt
import argparse
import numpy as np
from report_data import NAME
from wide_sources import CENTER,OUT,read

INK="#f2f8ff"
SUB="#a8bed3"
TEAL="#39deed"
GOLD="#ffb153"


class Drawing:
    def __init__(self,title,height):
        self.items = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 {height}" width="920" height="{height}" role="img">',
            f'<title>{escape(title)}</title>','<rect width="100%" height="100%" fill="#000"/>',
            '<g font-family="Helvetica Neue,Helvetica,Arial,sans-serif">']

    def label(self,x,y,text,size=16,color=INK,bold=False,align="start"):
        weight=650 if bold else 400
        self.items.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{align}" font-weight="{weight}">{escape(text)}</text>')

    def line(self,x,y,r,s,color=SUB,width=1,dashed=False):
        dash='stroke-dasharray="4 5"' if dashed else ''
        self.items.append(f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{r:.2f}" y2="{s:.2f}" stroke="{color}" stroke-width="{width}" {dash}/>')

    def circle(self,x,y,r,color,width=1,fill="none",dashed=False):
        dash='stroke-dasharray="5 5"' if dashed else ''
        self.items.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" stroke="{color}" stroke-width="{width}" {dash}/>')

    def finish(self):
        return "\n".join([*self.items,"</g></svg>",""])


def holes():
    d = Drawing("Main vent clearances",394)
    d.label(24,35,"Both Ø4 mm openings stay centered",23,INK,True)
    for x,color,text,dashed in ((24,TEAL,"3.65 mm wide relief",False),(272,GOLD,"3.35 mm centered relief",True)):
        d.line(x,62,x+29,62,color,3,dashed)
        d.label(x+39,68,text,16,color)
    d.label(895,68,"Nominal ground radii",16,SUB,False,"end")
    d.line(460,90,460,369,"#283746")
    for index,hole in enumerate(read(OUT/"copper.json")["vents"]):
        offset = 460*index
        a,b = hole["center_mm"]
        cx,cy,scale = offset+131,229,21
        ref = hole["nearest"]["F.Cu"]["feature"]
        name,pole = ref.split(".")
        d.circle(cx,cy,3.65*scale,TEAL,2.5)
        d.circle(cx,cy,3.35*scale,GOLD,2, "none",True)
        d.circle(cx,cy,2*scale,INK,1.8,"#152733")
        d.line(cx-5,cy,cx+5,cy,INK)
        d.line(cx,cy-5,cx,cy+5,INK)
        for folder in (CENTER,OUT):
            pad = next(p for p in read(folder/"main-geometry.json")["parts"][name]["pads"] if p[0]==pole)
            px,py = cx+scale*(pad[2]-a),cy+scale*(pad[3]-b)
            prior = folder==CENTER
            if prior and index==0:
                continue
            d.circle(px,py,pad[4]*scale/2,GOLD if prior else INK,1.8,"none" if prior else "#334b61",prior)
            if not prior:
                d.circle(px,py,pad[7]*scale/2,SUB,1,"#000")
        d.label(px+31,py+6,ref,16,INK,True)
        tx = offset+245
        d.label(tx,169,"C29" if index==0 else "C30",23,INK,True)
        d.label(tx,195,f"X {a:.2f} mm",16,SUB)
        d.label(tx,229,"Nearest outer pad",15,SUB)
        d.label(tx,255,f'{hole["nearest"]["F.Cu"]["gap_mm"]:.3f} mm',21,INK,True)
        d.label(tx,289,"Inner ground",15,SUB)
        d.label(tx,315,f'{hole["nearest"]["In1.Cu"]["gap_mm"]:.3f} mm',21,TEAL,True)
    d.label(24,373,"Wide relief gaps from the opening edge",15,SUB)
    d.line(755,364,860,364,INK,2)
    for x in (755,860):
        d.line(x,358,x,370,INK,2)
    d.label(807,353,"5 mm",15,INK,False,"middle")
    return d.finish()


def plate():
    d = Drawing("Copper power for 1 mA through the split plate load",472)
    info = read(OUT/NAME)["wide"]
    d.label(24,36,"One plate load  ·  1 mA total",23,INK,True)
    d.label(895,36,f'{info["plate_load_total_nW_at_1mA"]:.2f} nW in copper',20,INK,True,"end")
    d.label(24,67,f'B_PRE  ·  In2.Cu    {info["B_PRE_first_mohm"]:.2f} nW',16,TEAL,True)
    d.label(280,67,f'DR_P3  ·  In3.Cu    {info["DR_P3_aggregate_mohm"]:.2f} nW',16,GOLD,True)
    d.label(895,67,"Each resistor branch carries 0.5 mA",16,SUB,False,"end")
    parts = read(OUT/"main-geometry.json")["parts"]
    # Keep the scale identical on each axis in the plan view.
    def xy(x,y):
        return 175+(x-194.815)*13,126+(y-79.5)*13
    sets = []
    with np.load(OUT/"main-ports.npz",allow_pickle=False) as primary, np.load(OUT/"physical-ports.npz",allow_pickle=False) as extra:
        for net,color,table,field in (("B_PRE",TEAL,primary["B_PRE"],"B_PRE_first_mohm"),
                                       ("DR_P3",GOLD,extra["DR_P3"],"DR_P3_aggregate_mohm")):
            power = 1000*(table[:,4] if net=="B_PRE" else .25*table[:,4:].sum(axis=1))
            assert abs(power.sum()-info[field])<1.e-5
            assert set(table[power>1.e-6,1])=={2 if net=="B_PRE" else 3}
            cells = defaultdict(float)
            for row,w in zip(table,power,strict=True):
                i,j = row[2:4]
                x,y = (i,j) if row[0] else (.5*(i+.5),.5*(j+.5))
                cells[x,y] += float(w)
            sets.append((color,cells))
    peak = max(max(values.values()) for _,values in sets)
    for color,values in sets:
        for (x,y),v in values.items():
            if v<peak*1.e-6:
                continue
            a,b = xy(x,y)
            if a<4 or a>915 or b<75 or b>449:
                continue
            op = .25+.75*sqrt(v/peak)
            d.items.append(f'<rect x="{a-3.25:.2f}" y="{b-3.25:.2f}" width="6.5" height="6.5" fill="{color}" opacity="{op:.4f}"/>')
    for ref in ("R21","R146"):
        a,b = [xy(p[2],p[3]) for p in parts[ref]["pads"]]
        d.line(*a,*b,SUB,1.5,True)
        d.label((a[0]+b[0])/2,a[1]-9,ref+"  ·  200 kΩ",15,INK,True,"middle")
    for name,number in (("R21","1"),("R21","2"),("R146","1"),("R146","2"),("J1007","2"),("J1003","1")):
        p = next(q for q in parts[name]["pads"] if q[0]==number)
        a,b = xy(p[2],p[3])
        d.circle(a,b,p[7]*6.5,INK,1.5,"#000")
        if name.startswith("J"):
            if name=="J1007":
                d.label(a-22,b+5,name+"."+number,16,INK,True,"end")
            else:
                d.label(a,b-24,name+"."+number,16,INK,True,"middle")
    d.line(507,222,533,191,INK)
    d.label(542,190,"Separate copper layers",15,INK)
    d.label(24,442,"Brighter cells carry more loss",15,SUB)
    d.label(895,444,"0.5 mm copper tiles  ·  layers shown together",15,SUB,False,"end")
    return d.finish()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    for name,fn in (("vent-gaps.svg",holes),("plate-loss.svg",plate)):
        data = fn()
        if args.record:
            (OUT/name).write_text(data)
        assert (OUT/name).read_text()==data
        print(name,len(data))
