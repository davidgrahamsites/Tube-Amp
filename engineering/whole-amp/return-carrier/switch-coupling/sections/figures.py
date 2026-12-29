"""Plot the open edges and two independent tests of mesh sensitivity."""
from pathlib import Path
import json
import math

from cases import HERE, CASES

E = HERE / "evidence"
PALETTE = {"center": "#61e5fb", "band": "#ffba60", "wider": "#e6b7ff", "pads": "#ff8291"}
NAMES = {"center": "Center", "band": "Two rows", "wider": "Wide", "pads": "Pads"}


def cuts(audio=True):
    # Reuse the reviewed board view at 34 pixels per mm. Each field cut is in KiCad coordinates.
    view = (HERE.parent / "evidence/ports.svg").read_text().splitlines()
    doc = [view[0].replace("770","850"), view[1].replace("770","850"),
           view[2].replace("U2 switch coupling","U2 field sections"), *view[3:5]]
    for line in view[5:-2]:
        if 'stroke="white"' in line or 'width="192"' in line or 'font-size="18"' in line:
            continue
        doc.append(line)
    keys = ("band", "center") if audio else ("wider","band","center","pads")
    for i,name in enumerate(keys):
        a,b,c,d = CASES[name][0]
        x,y = 43+34*(a-140),72+34*(b-89)
        color = PALETTE[name]
        dash = ("10 5","4 4","18 5 3 5","14 3")[i]
        doc.append(f'<rect x="{x}" y="{y}" width="{34*(c-a)}" height="{34*(d-b)}" fill="none" stroke="{color}" stroke-width="2.4" stroke-dasharray="{dash}"/>')
        left=38+i*(387 if audio else 277)
        doc.append(f'<path d="M{left} 764h47" stroke="{color}" stroke-width="4" stroke-dasharray="{dash}"/>')
        doc.append(f'<text x="{left+61}" y="771" font-size="21" fill="{color}">{NAMES[name]} · {CASES[name][2]} vias</text>')
    for x,y,tx,ty,txt in [(614,377,806,311,"OUTPL · 1"),(614,421,806,514,"OUTNL · 2"),
                          (424,377,106,304,"3 · LINP"),(424,399,106,466,"4 · LINN")]:
        a=tx-6 if x>510 else tx+112
        doc.append(f'<path d="M{x} {y} L{a} {ty-7}" stroke="#fff" stroke-width="1.5"/>')
        doc.append(f'<text x="{tx}" y="{ty}" fill="#fff" stroke="black" stroke-width="6" paint-order="stroke" font-weight="600" font-size="20">{txt}</text>')
    doc.append('<text x="45" y="817" fill="#bcd1e6" font-size="19">The ports are white. Open ends replace the output paths to L1 and L2.</text></svg>')
    (E/("audio-cuts.svg" if audio else "cuts.svg")).write_text("\n".join(doc)+"\n")


def trend():
    series = []
    for name, case in [("center","extended"),("band","band"),("wider","wider")]:
        raw = json.loads((E/(case+"-analysis.json")).read_text())
        series.append((name,raw["points"][0]["history"][1:]))
    limit = max(rows[-1]["step"] for _, rows in series)
    items = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="680" viewBox="0 0 1100 680" font-family="Arial, sans-serif">',
             '<title>Changes between successive 200 MHz solutions on T05-K</title><rect width="1100" height="680" fill="#081b2b"/>']

    def text(x,y,caption,color="#e7f5ff",size=18,anchor="start"):
        items.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}">{caption}</text>')

    def line(x,y,x1,y1,color,dash="none",thickness=1):
        items.append(f'<path d="M{x},{y} L{x1},{y1}" stroke="{color}" stroke-dasharray="{dash}" stroke-width="{thickness}"/>')

    def xcoord(step):
        return 107 + 950*(step-2)/(limit-2)

    text(25,37,"T05-K    /    200 MHz",size=23)
    for j,(name,rows) in enumerate(series):
        left=459+195*j
        line(left,31,left+31,31,PALETTE[name],thickness=4)
        text(left+42,38,NAMES[name])
    options = [
        ("Largest change in the four-port matrix", 0.002, [1,0.1,0.01,0.002,0.0005],lambda r:r["delta_s"]),
        ("Larger change of the two pickup terms, %", 10, [200,100,50,20,10,5,2,1],lambda r:max(r["shift"])*100)]
    for p,(caption,target,marks,get) in enumerate(options):
        top=108+287*p
        hi=max(marks)*1.3
        lo=min(marks)
        vals=[get(r) for _,rows in series for r in rows]
        lo,hi=min(lo,min(vals)*.9),max(hi,max(vals)*1.1)
        def Y(v):
            return top+209*math.log(hi/v)/math.log(hi/lo)
        text(25,top-19,caption,size=21)
        for value in marks:
            y=Y(value)
            highlight = value==target
            color="#ffffff" if highlight else "#a3bcd1"
            line(105,y,1058,y,"#c4e6fa" if highlight else "#32495c","8 4" if highlight else "none")
            text(93,y+6,f"{value:g}",color,17,"end")
        for step in range(2,limit+1,2):
            text(xcoord(step),top+232,step,"#b9d1e3",17,"middle")
        for name,rows in series:
            color=PALETTE[name]
            pts=[(xcoord(row["step"]),Y(get(row))) for row in rows]
            for a,b in zip(pts,pts[1:]):
                line(*a,*b,color,thickness=2.5)
            for (x,y),row in zip(pts,rows):
                items.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{color}"><title>{name} pass {row["step"]} · {get(row):.5g}</title></circle>')
    text(107,662,"Pass number     /     Dashed lines mark the two limits. Both scales are logarithmic.",size=18)
    (E/"changes.svg").write_text("\n".join(items+["</svg>",""]))


if __name__=="__main__":
    cuts()
    cuts(False)
    trend()
