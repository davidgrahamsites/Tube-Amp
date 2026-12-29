"""Show changed tracks in their board coordinates and the retained B_RECT overlap."""
import argparse
from contextlib import nullcontext
from pathlib import Path
import sys
from spread_plan import E, LAYOUT, RESULT, changes, read, sha
from spread_build import CACHE, CHECK, GEO, build
from spread_faces import fill_path
from projected import project
from adapter import load_board

INK = {"B_RAW":"#ff726e","B_RECT":"#ffd76b","B_SCREEN":"#59baff","HV_B":"#ff91c9",
       "HV_A":"#ffad5e","HV_MID_A":"#ffad5e","HV_MID_B":"#ff91c9"}


def render(path,receipt):
    assert path.resolve().is_relative_to(CACHE.resolve()) and sha(path)==receipt["audit"]["board_hash"]
    geom = read(GEO)
    assert geom["pcb_hash"]==sha(path)
    board = load_board(path)
    ground = next(z.fills["In6.Cu"] for z in board.zones if z.net=="GND" and "In6.Cu" in z.fills)
    before,new,plan = changes()
    routes = read(E/"power-routing.json")
    unchanged = [s for i,s in enumerate(routes["tracks"]) if i not in plan["remove_track_indices"]]
    selected = [s for s in unchanged+plan["tracks"] if s[0] in INK]
    records = read(RESULT/"spacing.json")
    assert records["pcb_hash"]==sha(path)
    contact = project(new)["B_RECT",5].intersection(ground)
    hit = records["adjacent_fills"]["B_RECT/In5.Cu"]
    assert round(contact.area,6)==next(f["area_mm2"] for f in hit if f["net"]=="GND")
    lines = []
    add = lines.append
    add('''<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title description" viewBox="0 0 1280 843">
<title id="title">Power and Control copper trial</title>
<desc id="description">Component side. The B_RAW track now uses In3. The two rings identify crossings separated from In5 by an empty In4 location. Hatching identifies B_RECT over the In6 ground plane.</desc>
<defs>
<clipPath id="plot"><rect x="155" y="0" width="114" height="63"/></clipPath>
<pattern id="lines" width=".48" height=".48" patternUnits="userSpaceOnUse" patternTransform="rotate(40)"><rect width=".23" height=".48" fill="#17181a"/></pattern>
<style>text{font:19px Arial,sans-serif;fill:#f2f7ff}.id{font-size:1.72px;font-weight:bold;text-anchor:middle;paint-order:stroke;stroke:#000;stroke-width:.37px}.small{font-size:1.45px;text-anchor:middle;fill:#f0f7ff}</style>
</defs><rect width="1280" height="843" fill="#000"/>
<text x="35" y="36" style="font-size:24px;font-weight:bold">Spread trial  /  selected high-voltage traces</text>
<text x="1245" y="36" text-anchor="end">Component side  •  Board coordinates in mm</text>''')
    for i,(n,label) in enumerate([("HV_A","A pair"),("HV_B","B pair"),("B_RECT","B_RECT"),("B_RAW","B_RAW"),("B_SCREEN","B_SCREEN")]):
        x = 35+i*180
        add(f'<path d="M{x} 71h34" stroke="{INK[n]}" stroke-width="7"/>')
        add(f'<text x="{x+47}" y="78">{label}</text>')
    add('<path d="M1010 71h45" stroke="#ffd76b" stroke-width="9"/>')
    for i in range(8):
        add(f'<path d="M{1010+i*5.8} 76l7 -10" stroke="#000" stroke-width="2.2"/>')
    add('<text x="1066" y="78">Over ground</text>')
    add('<g transform="translate(42 101) scale(10.5) translate(-155 0)" clip-path="url(#plot)">')
    for x in range(160,270,10):
        add(f'<path d="M{x} 0v63" stroke="#172430" stroke-width=".07"/>')
        add(f'<text class="small" x="{x}" y="2.1">{x}</text>')
    for y in range(10,63,10):
        add(f'<path d="M155 {y}h114" stroke="#172430" stroke-width=".07"/>')
    refs = ("C29","C30","D3","D4","D5","D6","D510","D511","J1106","J1109","R503","R40","RV10")
    for ref in refs:
        x,y,u,v = geom["parts"][ref]["box"]
        add(f'<rect x="{x}" y="{y}" width="{u-x}" height="{v-y}" fill="none" stroke="#4d6b7b" stroke-width=".10"/>')
    for n,k,x,y,u,v,w in sorted(selected,key=lambda t:-t[1]):
        if k==7 and n.startswith("HV_MID"):
            continue
        add(f'<path d="M{x} {y}L{u} {v}" stroke="{INK[n]}" stroke-width="{w}" stroke-linecap="round" fill="none"/>')
    add(f'<path d="{fill_path(contact)}" fill="url(#lines)" fill-rule="evenodd"/>')
    for ref in refs:
        for num,n,x,y,w,h,r,dx,dy,_ in geom["parts"][ref]["pads"]:
            color = INK.get(n,"#8ba8c1")
            add(f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx="{r}" stroke="{color}" stroke-width=".20" fill="#000"/>')
            if ref in ("J1106","J1109","C29","C30") and num:
                add(f'<text class="small" x="{x}" y="{y+.50}">{num}</text>')
    for x,y,name in [(167,10.7,"J1106"),(253.6,15.7,"J1109"),(219.8,8,"D3"),(193,8,"D4"),
                     (213.5,40.2,"D5"),(192,40.2,"D6"),(240.3,38.2,"R503"),(198,58.4,"D510"),
                     (171.5,57.6,"D511"),(184.7,60,"C29"),(211.4,60,"C30"),
                     (190.5,20,"B_RECT   In5.Cu"),(197.2,30.8,"B_RAW   In3.Cu"),
                     (227.6,25.8,"HV_B   In4.Cu"),(213,49.1,"B_SCREEN   In5.Cu")]:
        add(f'<text x="{x}" y="{y}" class="id">{name}</text>')
    for i,region in enumerate(records["through_trace_pairs"],1):
        a,b,c,d = region["bounds_mm"]
        x,y = (a+c)*.5,(b+d)*.5
        add(f'<circle cx="{x}" cy="{y}" r="1.32" stroke="white" stroke-width=".21" fill="none"/>')
        add(f'<text x="{x+2.3}" y="{y-1.25}" class="id">{i}</text>')
    add('</g>')
    for y in range(10,63,10):
        add(f'<text x="33" y="{106+10.5*y}" text-anchor="end" style="font-size:16px">{y}</text>')
    add('''<path d="M42 101h1197v661.5H42Z" fill="none" stroke="#718fa5"/>
<text x="42" y="810">White rings  /  0.43 mm nominal dielectric across In3.Cu and In5.Cu</text>
<text x="1240" y="810" text-anchor="end">Only selected nets shown</text></svg>''')
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    cli.add_argument("--checked-board",type=Path)
    args = cli.parse_args()
    obtain = nullcontext((args.checked_board,read(CHECK))) if args.checked_board else build(False)
    with obtain as (path,receipt):
        candidate = render(path,receipt)
    out = RESULT/"tracks.svg"
    if args.record:
        out.write_text(candidate)
    assert out.read_text()==candidate

