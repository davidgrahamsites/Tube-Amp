"""Draw the two actual Power fills and the nearest terminal locations."""
from html import escape
from pathlib import Path
from shapely.geometry import Polygon,box
from shapely.ops import unary_union
from hv_source import RESULT,BASE,read,sha
from hv_inspect import parser,pair
from hv_ground import components,fills
from hv_plan import windows
from adapter import load_board


def svg_path(shape,fill,stroke="none",width=.05,extra=""):
    outlines = []
    for part in components(shape):
        if part.area<1.e-5:
            continue
        for ring in (part.exterior,*part.interiors):
            outlines.append("M"+" ".join(f"{x:.4f},{y:.4f}" for x,y in ring.coords)+"Z")
    if not outlines:
        return ""
    return f'<path d="{"".join(outlines)}" stroke="{stroke}" stroke-width="{width}" fill="{fill}" fill-rule="evenodd" {extra}/>'


def label(x,y,words,color="#fff",anchor="start",size=1.75):
    return (f'<text x="{x}" y="{y}" fill="{color}" text-anchor="{anchor}" font-size="{size}" '
            'font-weight="600" paint-order="stroke" stroke="black" stroke-linejoin="round" '
            f'stroke-width=".48">{escape(words)}</text>')


def plane(board):
    return fills(board)["In6.Cu","GND"]


def scene(a,b):
    region = box(155.,2.,217.,73.)
    lost = plane(a).difference(plane(b)).intersection(region)
    old = read(RESULT/"inspection.json")["ground"]
    assert abs(lost.area-old["removed_mm2"])<.0001
    ink,removed,high,low,cut = "#225581","#9470e6","#ffad39","#43e6da","#fcc5ff"
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1300 850" width="1300" height="850" '
             'font-family="Arial,Helvetica,sans-serif">',
             '<title>In6 ground below the two In5 routes</title>',
             '<desc>Compare filled ground before and after the two narrow copper exclusions. Violet marks all lost ground. Both capacitor ground pads stay in the blue fill.</desc>',
             '<rect width="1300" height="850" fill="#000"/>']
    for index,(board,title) in enumerate(((a,"Spread"),(b,"Clearance trial"))):
        dx = 20+640*index
        parts += [f'<text x="{dx}" y="35" font-size="28" fill="#fff" font-weight="bold">{title}</text>',
                  f'<rect x="{dx}" y="55" width="620" height="710" stroke="#537689" fill="none"/>',
                  f'<g transform="translate({dx} 55) scale(10) translate(-155 -2)">',
                  svg_path(plane(board).intersection(region),ink)]
        if index:
            parts.append(svg_path(lost,removed))
        for n,color in (("B_RECT",high),("B_SCREEN",low)):
            trace = unary_union([t.geom for t in board.tracks if t.net==n and t.layer=="In5.Cu"])
            parts.append(svg_path(trace.intersection(region),color))
        if index:
            for name,outline in windows().items():
                parts.append(svg_path(Polygon(outline),"none",cut,.15,'stroke-dasharray=".48 .30"'))
        for p in board.pads():
            if p.id not in ("D4.1","D6.1","D510.2","D511.2","J1106.1","J1106.3","J1106.5",
                           "C29.1","C29.2","C30.1","C30.2"):
                continue
            color = {"GND":"#87ccff","B_SCREEN":low,"B_RECT":high,"B_RAW":"#ced7dc"}[p.net]
            parts.append(svg_path(p.geom,color,"#000",.09))
            parts.append(f'<circle cx="{p.x}" cy="{p.y}" r=".42" fill="#000"/>')
        for x,y,text,color,anchor in (
            (186.,7.9,"D4.1",high,"start"),(181.7,40.25,"D6.1",high,"start"),
            (166.5,12.2,"J1106.1",high,"middle"),(166.5,27.3,"J1106.3","#d9e5ed","middle"),
            (166.5,42.7,"J1106.5",low,"middle"),
            (184.67,62.1,"C29","#fff","middle"),(211.53,62.1,"C30","#fff","middle"),
            (171.25,57.05,"D511.2",low,"middle"),(198.10,58.15,"D510.2",low,"middle"),
            (184.67,71.6,"C29.2","#aad9ff","middle"),(211.53,71.6,"C30.2","#aad9ff","middle")):
            parts.append(label(x,y,text,color,anchor))
        parts += ['<path d="M158 70v1h10v-1" fill="none" stroke="white" stroke-width=".2"/>',
                  label(163,69.4,"10 mm","#fff","middle",1.65),'</g>']
    for x,color,text in ((20,ink,"In6 ground"),(235,high,"B_RECT"),(411,low,"B_SCREEN"),
                         (620,removed,"Ground removed"),(925,cut,"Pour limit")):
        if color==cut:
            parts.append(f'<path d="M{x} 807h35" stroke="{cut}" stroke-width="3" stroke-dasharray="6 4"/>')
        else:
            parts.append(f'<rect x="{x}" y="797" width="35" height="20" rx="3" fill="{color}"/>')
        parts.append(f'<text x="{x+46}" y="815" font-size="22" fill="#fff">{text}</text>')
    parts.append('</svg>')
    return "\n".join(parts)+"\n"


if __name__=="__main__":
    args = parser().parse_args()
    with pair(args) as (a,b):
        assert sha(a)==BASE and sha(b)==read(RESULT/"checks.json")["audit"]["board_hash"]
        image = scene(load_board(a),load_board(b))
    file = RESULT/"windows.svg"
    if args.record:
        file.write_text(image)
    assert file.read_text()==image
    print("hv_drawing.py  /  checked",file.name)

