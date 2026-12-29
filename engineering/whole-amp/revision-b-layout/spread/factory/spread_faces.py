"""Draw both diode pairs from checked pad centers, tracks and the actual In1 fill."""
import argparse
from contextlib import nullcontext
from math import hypot
from pathlib import Path
import sys

from shapely.geometry import box
from spread_plan import LAYOUT, OUT as PARENT, RESULT, read, sha
from spread_build import CACHE, CHECK, GEO, build
sys.path.insert(0,str(LAYOUT/"current"))
from adapter import load_board

THEME = ("#ffad5e","#ff91c9")
PAIRS = (("D4","2","D3","1"),("D6","2","D5","1"))


def fill_path(poly):
    if not poly.area:
        return ""
    if poly.geom_type!="Polygon":
        return " ".join(fill_path(p) for p in poly.geoms)
    return " ".join("M"+" ".join(f"{x:.4f},{y:.4f}" for x,y in ring.coords)+" Z"
                    for ring in [poly.exterior,*poly.interiors])


def render(path,receipt):
    assert path.resolve().is_relative_to(CACHE.resolve()) and sha(path)==receipt["audit"]["board_hash"]
    geometry = read(GEO)
    assert geometry["pcb_hash"]==sha(path)
    parts = geometry["parts"]
    board = load_board(path)
    ground = next(z.fills["In1.Cu"] for z in board.zones if z.net=="GND" and "In1.Cu" in z.fills)
    items = []
    add = items.append
    add('''<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" viewBox="0 0 1280 695">
<title id="title">Outer copper at the A and B rectifier midpoints</title>
<desc id="desc">D4 and D3 have 6.8 millimeter wide copper. D6 and D5 have 8.4 millimeter wide copper. Shaded blue shows the ground fill directly below the front layer. Both pairs sit inside its openings.</desc>
<style>text{font:20px Arial,sans-serif;fill:#edf5ff}.heading{font-weight:700;font-size:25px}.label{font-size:1.02px;paint-order:stroke;stroke:#000;stroke-width:.22;text-anchor:middle}.value{font-size:1.05px;paint-order:stroke;stroke:#000;stroke-width:.25;font-weight:700}</style>
<rect width="1280" height="695" fill="#000"/>
<text x="30" y="40" class="heading">Rectifier midpoints  /  identical copper on both faces</text>
<rect x="848" y="23" width="31" height="18" fill="#15354c" stroke="#59a4c8" />
<text x="892" y="40">In1.Cu ground behind the front face</text>''')
    def pad(n,p):
        return next(a for a in parts[n]["pads"] if a[0]==p)
    for i,(left,lp,right,rp) in enumerate(PAIRS):
        net = ("HV_MID_A","HV_MID_B")[i]
        first,second = [s for s in receipt["added"] if s[0]==net]
        assert first[1]==0 and second[1]==7 and first[2:]==second[2:]
        _,_,a,y,b,v,width = first
        color = THEME[i]
        x0 = (a+b)*.5-14
        y0 = (0.,31.)[i]
        xpos = 32+i*641
        add(f'<text x="{xpos}" y="91" class="heading" style="fill:{color}">{net}  /  {width:.2f} mm wide</text>')
        add(f'<text x="{xpos+586}" y="91" text-anchor="end">{left}.{lp}  to  {right}.{rp}</text>')
        add(f'<g transform="translate({xpos},118) scale(21) translate({-x0},{-y0})">')
        clip = box(x0,y0,x0+28,y0+24)
        region = ground.intersection(clip).simplify(.012,preserve_topology=True)
        add(f'<path d="{fill_path(region)}" fill-rule="evenodd" stroke-width=".065" stroke="#4c8eb3" fill="#15354c"/>')
        add(f'<path d="M{a} {y}H{b}" stroke-linecap="round" stroke-width="{width}" stroke="{color}"/>')
        if not i:
            add(f'<path d="M{x0} 0h28" stroke-width=".12" stroke="#f1f6ff"/>')
            add(f'<text x="{x0+22}" y="1.57" class="label">Board edge</text>')
            edge = y-width/2
            x = a-5.45
            add(f'<path d="M{x} 0V{edge}H{a} M{x-.35} {edge}h.7" fill="none" stroke="#fbfdff" stroke-width=".08"/>')
            add(f'<text x="{x+.6}" y="3.45" class="value">5.75 mm</text>')
        else:
            p = pad("D510","2")
            vx,vy = p[2]-a,p[3]-y
            length = hypot(vx,vy)
            x1,y1 = a+vx*.5*width/length,y+vy*.5*width/length
            x2,y2 = p[2]-vx*.5*p[4]/length,p[3]-vy*.5*p[4]/length
            add(f'<path d="M{x1} {y1}L{x2} {y2} M{x1-.45} {y1}h.9 M{x2-.45} {y2}h.9" stroke-width=".08" stroke="#f5fbff"/>')
            add(f'<text class="value" x="{x1+.65}" y="{(y1+y2)/2}">{hypot(x2-x1,y2-y1):.3f} mm</text>')
            add(f'<circle cx="{p[2]}" cy="{p[3]}" r="{p[4]/2}" stroke-width=".11" fill="#101c30" stroke="#79d7ff"/>')
            add(f'<circle cx="{p[2]}" cy="{p[3]}" r="{p[7]/2}" fill="#000"/>')
            add(f'<text class="label" x="{p[2]+4.7}" y="{p[3]+.28}">D510.2</text>')
        for j,(part,pin) in enumerate(((left,lp),(right,rp))):
            _,name,x,cy,w,h,r,drill,_,_ = pad(part,pin)
            assert name==net
            add(f'<rect x="{x-w/2}" y="{cy-h/2}" width="{w}" height="{h}" rx="{r}" fill="#24252b" stroke-width=".1" stroke="#fff"/>')
            add(f'<circle cx="{x}" cy="{cy}" r="{drill/2}" fill="#000" stroke="#ffe3ad" stroke-width=".09"/>')
            label_x = x+(-1 if j==0 else 1)*2.4
            label_y = cy+(-2.28 if i==0 else -3.8)
            add(f'<text class="label" x="{label_x}" y="{label_y}">{part}.{pin}</text>')
        add(f'<path d="M{x0} {y0}h28v24h-28z" fill="none" stroke="#3e6072" stroke-width=".05"/>')
        add('</g>')
    add('''<path d="M35 648v13m0-6.5h105m0-6.5v13" stroke="white" stroke-width="2"/>
<text x="155" y="661">5 mm</text>
<text x="1260" y="661" text-anchor="end">Mask openings and 1.70 mm drills unchanged  •  Front view</text>
</svg>''')
    return "\n".join(items)+"\n"


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    cli.add_argument("--checked-board",type=Path)
    args = cli.parse_args()
    obtain = nullcontext((args.checked_board,read(CHECK))) if args.checked_board else build(False)
    with obtain as (path,receipt):
        figure = render(path,receipt)
    out = RESULT/"faces.svg"
    if args.record:
        out.write_text(figure)
    assert out.read_text()==figure

