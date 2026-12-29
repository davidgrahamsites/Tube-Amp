"""Show actual face openings separately from selected inner copper on a black field."""
from html import escape
from shapely.geometry import Point,box
from shapely.ops import unary_union
from seal_inputs import CENTERS,RADIUS
from seal_copper import pad_shape,features

AREA = box(167.,46.5,229.,75.)
INK = {"B_RAW":"#ffb64b","GND":"#78ceff","B_SCREEN":"#ff8fc5"}
SCALE = 17
WIDTH = 1102


def paths(shape):
    if shape.geom_type=="Polygon":
        if shape.area>1.e-8:
            for ring in (shape.exterior,*shape.interiors):
                yield "M"+" ".join(f"{x:.4f},{y:.4f}" for x,y in ring.coords)+"Z"
    elif hasattr(shape,"geoms"):
        for p in shape.geoms:
            yield from paths(p)


def polygon(shape,color,edge="none",width=.05):
    path = "".join(paths(shape.intersection(AREA)))
    if not path:
        return ""
    return f'<path d="{path}" fill="{color}" stroke="{edge}" stroke-width="{width}" fill-rule="evenodd"/>'


def text(x,y,words,size,color="#fff",anchor="start",outline=0):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" '
            f'stroke="#000" stroke-width="{outline}" stroke-linejoin="round" paint-order="stroke">'
            f'{escape(words)}</text>')


def open_page(title,note,height):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" '
            f'height="{height}" font-family="Arial,Helvetica,sans-serif" font-weight="600">',
            f'<title>{escape(title)}</title><desc>{escape(note)}</desc>',
            f'<rect width="{WIDTH}" height="{height}" fill="black"/>']


def panel(offset,title):
    return [text(24,offset+32,title,26),
            f'<g transform="translate(24 {offset+53}) scale({SCALE}) translate(-167 -46.5)">',
            '<rect x="167" y="46.5" width="62" height="28.5" fill="none" stroke="#354757" stroke-width=".07"/>']


def common(board,buried=False):
    result = []
    for ref,(x,y) in CENTERS.items():
        result.append(f'<circle cx="{x}" cy="{y}" r="{RADIUS}" fill="none" stroke="#fff" '
                      'stroke-width=".115" stroke-dasharray=".55 .24"/>')
        result.append(text(x,71.45 if buried else 49.25,ref,1.48,"#fff","middle",.26))
    for p in board.pads():
        if p.ref not in {"C29","C30","C28","D510","D511"} or not p.geom.intersects(AREA):
            continue
        if not p.number:
            result.append(polygon(pad_shape(p),"#293945","#bdcbd5",.065))
            continue
        result.append(polygon(pad_shape(p),INK[p.net],"#000",.07))
        result.append(f'<circle cx="{p.x}" cy="{p.y}" r="{p.drill/2}" fill="#000"/>')
        if p.ref in CENTERS:
            result.append(text(p.x,p.y+.48,"+" if p.number=="1" else "−",1.45,INK[p.net],"middle"))
    return result


def legend(offset):
    result = []
    for x,name,color in [(24,"B_RAW",INK["B_RAW"]),(214,"GND",INK["GND"]),(373,"B_SCREEN",INK["B_SCREEN"]),
                         (606,"Unplated slot","#536b7e")]:
        result.append(f'<rect x="{x}" y="{offset-16}" width="28" height="18" fill="{color}"/>')
        result.append(text(x+38,offset,name,19))
    result.append(f'<path d="M831 {offset-7}h40" stroke="white" stroke-width="2" stroke-dasharray="7 4"/>')
    result.append(text(882,offset,"Ø23 mm case",19))
    return result


def face(board):
    title = "Seal side and solder side • both layouts"
    result = open_page(title,"Two terminal lands and one unplated slot per case. All other copper lies outside the two dashed circles on each outer face.",615)
    result += panel(0,title)+common(board)
    for x,y,label,key in [(171.25,50.55,"D511.2","B_SCREEN"),(198.1,51.6,"D510.2","B_SCREEN"),
                          (171.25,71.4,"D511.1","B_RAW"),(198.1,72.4,"D510.1","B_RAW"),(225.4,63.35,"C28.1","GND")]:
        result.append(text(x,y,label,1.12,INK[key],"middle",.20))
    for x,y in CENTERS.values():
        result.append(text(x,y+.35,"11 × 1.3",.98,"#dce8ef","middle"))
    result.append("</g>")
    result += legend(584)+["</svg>"]
    return "\n".join(result)+"\n"


def foil(board,offset,title):
    result = panel(offset,title)
    rows = [p for p in features(board) if p.kind in ("fill","track") and
            p.net in INK and p.geom.intersects(AREA) and not set(p.layers)&{"F.Cu","B.Cu"}]
    fill = unary_union([p.geom for p in rows if p.net=="GND" and p.kind=="fill"])
    result.append(polygon(fill,"#183f63"))
    for key in ("GND","B_RAW","B_SCREEN"):
        wires = unary_union([p.geom for p in rows if p.net==key and p.kind=="track"])
        result.append(polygon(wires,INK[key]))
    result += common(board,True)
    result.append("</g>")
    return result


def inner(old,new):
    title = "Selected inner supply and ground copper"
    result = open_page(title,"The first drawing shows B1. The second shows the Power review. Dark blue is the union of In1 and In6 ground fills. Pale blue shows ground tracks.",1170)
    result += foil(old,0,"B1 • B_RAW on In2.Cu and In5.Cu")
    result += foil(new,554,"Power review • B_RAW on In3.Cu")
    result += legend(1143)+["</svg>"]
    return "\n".join(result)+"\n"

