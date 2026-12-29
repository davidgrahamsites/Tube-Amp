"""Draw selected copper directly from the replayed trace list and pad survey."""
from html import escape
from drawing import rect

INK = {"HV_A":"#ffb26d","HV_B":"#ec95db","HV_MID_A":"#ffb26d","HV_MID_B":"#ec95db",
       "B_RECT":"#f9d56a","B_RAW":"#ff796f","B_SCREEN":"#60bbff",
       "BIAS_MIN":"#b5abff","GND":"#6ff5dc"}


def map_svg(data, plan, original):
    result = []
    add = result.append
    add('''<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="name desc" viewBox="0 0 1320 998">
<title id="name">J1109 rectifier and center-tap copper</title>
<desc id="desc">Both red winding leads run through two diodes to J1106.1. J1106.3 feeds the reservoir. A separate ground trace joins C29.2 and J1107.1. The two white rings indicate adjacent-layer trace crossings.</desc>
<defs>
<clipPath id="window"><rect x="120" y="0" width="154" height="108"/></clipPath>
<style>text{font-family:Arial,sans-serif;fill:#f2f6ff;stroke:none} .id{font-size:2.04px;text-anchor:middle;font-weight:bold;stroke:#000;stroke-width:.55;paint-order:stroke}</style>
</defs>
<rect width="1320" height="998" fill="#000"/>
<text x="28" y="36" font-size="24" font-weight="bold">Power and Control  /  J1109 to the rectifier</text>
<text x="1290" y="36" font-size="18" text-anchor="end">Component side  •  Selected tracks  •  mm</text>''')
    names = [("A path","HV_A"),("B path","HV_B"),("B_RECT","B_RECT"),("B_RAW","B_RAW"),
             ("B_SCREEN","B_SCREEN"),("GND","GND"),("BIAS_MIN","BIAS_MIN")]
    for i,(name,signal) in enumerate(names):
        x = 30+181*i
        add(f'<path d="M{x} 71h43" stroke-width="7" stroke="{INK[signal]}"/>')
        add(f'<text x="{x+53}" y="78" font-size="19">{name}</text>')
    add('<g transform="translate(28 99) scale(8.18) translate(-120 0)" clip-path="url(#window)">')
    add('<g stroke="#5c758a" fill="none">')
    for ref,p in data["parts"].items():
        a,b,c,d = p["box"]
        if c<120 or a>274 or b>108:
            continue
        add(rect(p["box"],'stroke-width=".14"'))
    add('</g>')
    # Keep complete surrounding supply lines. Show only the two revised ground traces.
    fixed = [t for t in original if t[0] in ("B_SCREEN","B_RAW")]
    jobs = sorted(fixed+plan["tracks"],key=lambda z:-z[1])
    for name,k,x,y,u,v,width in jobs:
        label = escape(f'{name}  {data["layers"][k]}  {width:.2f} mm')
        add(f'<path d="M{x} {y}L{u} {v}" stroke-linecap="round" stroke-width="{width}" '
            f'stroke="{INK[name]}" fill="none"><title>{label}</title></path>')
    for ref,p in data["parts"].items():
        if ref not in ("J1109","J1106","J1107","JP024","JP025","J1111","D510","D511",
                       "J1110","D3","D4","D5","D6","C29","C30","R501","R546","R440","R503","RV10"):
            continue
        for pin,net,x,y,w,h,r,dx,dy,_ in p["pads"]:
            col = INK.get(net,"#8aa5bb")
            add(rect([x-w/2,y-h/2,x+w/2,y+h/2],f'stroke="{col}" fill="#000" stroke-width=".27" rx="{r}"'))
            if ref in ("J1109","J1106","J1107","C29","C30") and pin:
                add(f'<text x="{x}" y="{y+.54}" text-anchor="middle" font-size="1.55">{pin}</text>')
    for name,x,y,rot in (
        ("J1109",253.7,15.7,0), ("D3",219.8,8,0), ("D4",193.2,8,0),
        ("D5",213.5,40.3,0),("D6",189,40.3,0), ("R503",240,38.2,0),
        ("J1106",167.5,10.55,0), ("JP025",150.6,10.55,0),("JP024",134.1,10.55,0),
        ("J1107",144.5,103.15,0),("J1110",128.1,103.15,0),
        ("J1111",151.3,64.9,0), ("C29",184.6,71.5,0), ("C30",211.5,71.5,0),
        ("R501",163,87.75,0),("R546",163,100.75,0), ("R440",253.2,51.8,-90),
        ("D510",198.8,60.8,-90), ("D511",172,60.8,-90),
        ("HV_A  F.Cu",233.3,5.8,0), ("HV_B  In2.Cu",229.5,26.1,0),
        ("B_RECT  In5.Cu",190,20.7,0), ("B_RAW  In4.Cu",197.5,33,0),
        ("B_SCREEN  In1.Cu",143.8,33.5,-90), ("GND  In6.Cu",184.9,78.6,0)):
        add(f'<text class="id" transform="translate({x} {y}) rotate({rot})">{name}</text>')
    for i,(x,y) in enumerate(((176.6,31.4),(186.6,48.25)),start=1):
        add(f'<circle cx="{x}" cy="{y}" r="1.55" fill="none" stroke="white" stroke-width=".26"/>')
        add(f'<text class="id" x="{x+2.8}" y="{y-1.3}">{i}</text>')
    add('</g></svg>')
    return "".join(result)+"\n"

