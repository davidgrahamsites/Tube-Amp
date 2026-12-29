"""Locate the changed full-plane loss without performing another current or heat solve."""
from collections import defaultdict
from html import escape
from shapely.geometry import LineString,box
from hv_source import BASE,REF,RESULT,read,sha
from hv_inspect import pair,parser,save
from hv_ground import fills
from hv_drawing import svg_path
from adapter import load_board


def distribute(folder):
    data = read(folder/"power-plane.json")
    row = data["group"]
    assert row["calculation_A"]==.01 and row["grid_mm"]==.075
    assert (row["source"],row["sink"])==("J1107.1","C29.2")
    assert read(folder/"power-foil.json")["tile_mm"]==.5
    regions = defaultdict(float)
    cells = defaultdict(float)
    planes = [0.]*8
    for layer,i,j,value in row["tile_W"]:
        nW = value*1.e9
        planes[layer] += nW
        cells[(i//4)*2,(j//4)*2] += nW
        x,y = .5*i+.25,.5*j+.25
        key = "strip" if 117<x<216 and 60<y<102 else (
              "near_windows" if 158<x<205 and 7<y<56 else "other")
        regions[key] += nW
    assert abs(sum(regions.values())-sum(planes))<1.e-7
    assert abs(sum(planes)+1.e9*row["hole_W"]-1.e9*row["watts"]*(1-row["omitted_fraction"]))<1.e-7
    meta = dict(by_layer_nW=planes,regions_nW=dict(regions),holes_nW=row["hole_W"]*1.e9,
                discarded_nW=row["watts"]*row["omitted_fraction"]*1.e9,total_nW=row["watts"]*1.e9)
    return cells,meta


def section(board):
    layers = fills(board)
    cut = LineString([(155.105,75.),(155.105,84.)])
    six = layers["In6.Cu","GND"].intersection(cut)
    assert layers["In1.Cu","GND"].intersection(cut).is_empty
    assert six.geom_type=="LineString" and 1.60<six.length<1.65
    return dict(x_mm=155.105,extent_y_mm=[75.,84.],In6_y_mm=[six.bounds[1],six.bounds[3]],
                In6_width_mm=six.length,In1_width_mm=0.)


def analyze(old,new):
    a,previous = distribute(REF)
    b,changed = distribute(RESULT)
    pos = max(a,key=a.get)
    assert pos==max(b,key=b.get)==(154,78)
    delta = {xy:b[xy]-a[xy] for xy in sorted(set(a)|set(b))}
    assert max(delta,key=delta.get)==pos
    assert section(old)==section(new)
    records = dict(source_plane=sha(REF/"power-plane.json"),target_plane=sha(RESULT/"power-plane.json"),
        calculation_A=.01,bin_width_mm=2,earlier=previous,later=changed,
        strip_mm=[117.,60.,216.,102.],near_windows_mm=[158.,7.,205.,56.],
        largest_foil_increase=dict(top_left_mm=list(pos),before_nW=a[pos],after_nW=b[pos],
                                    delta_nW=delta[pos],percent=100*delta[pos]/a[pos]),
        section=section(new),limits=["Bin by 0.5 mm tile center. Sum the retained foil on every layer.",
                 "The bins exclude barrel heating and each plane's small discarded tail.",
                 "The section measures one vertical cut at the center of the J1111 slot.",
                 "Loss at 10 mA does not predict actual operating temperature."],
        release=False,hardware_verified=False)
    return records,delta


def text(x,y,words,size=19,color="#fff",align="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" fill="{color}" '
            f'stroke="black" stroke-width="4" stroke-linejoin="round" paint-order="stroke">{escape(words)}</text>')


def diagram(rows,delta,board):
    elements = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1250 645" width="1250" height="645" '
                'font-family="Arial,Helvetica,sans-serif" font-weight="600">',
        '<title>Ground return loss change and the J1111 ground neck</title>',
        '<desc>Orange shows an increase and cyan shows a decrease. The largest change occurs between the J1111 slot and R501.1. This view shows calculated loss, not temperature.</desc>',
        '<rect width="1250" height="645" fill="#000"/>',
        text(24,36,"Change in ground loss at 10 mA",27),text(666,36,"Ground below the J1111 slot",27),
        text(24,66,"All ground foil • 2 × 2 mm bins",19,"#bacdd9"),
        text(666,66,"In6.Cu • same shape in both trials",19,"#bacdd9")]
    fillscale = ["#66f1f5","#189fae","#0a5e70","#121e2b","#954317","#e37127","#ffbe55","#fff0a6"]
    levels = [-.25,-.05,-.01,.01,.05,.25,1.]
    def px(x):
        return 24+(x-132)*7
    def py(y):
        return 91+(y-36)*7
    for x in range(132,216,2):
        for y in range(36,102,2):
            value = delta.get((x,y),0.)
            color = fillscale[sum(value>=limit for limit in levels)]
            elements.append(f'<rect x="{px(x)}" y="{py(y)}" width="14" height="14" fill="{color}"/>')
    elements.append('<rect x="24" y="91" width="588" height="462" stroke="#89b8d0" fill="none"/>')
    elements += [f'<rect x="{px(154)-1}" y="{py(78)-1}" width="16" height="16" stroke="#fff" stroke-width="2" fill="none"/>',
                 f'<path d="M{px(155)} {py(78)-2}v-56h-54" fill="none" stroke="white" stroke-width="2"/>',
                 text(45,py(78)-67,"+2.227 nW",21,"#fff0ad")]
    for pad in board.pads():
        if pad.id in ("C29.2","C30.2","J1107.1"):
            x,y = px(pad.x),py(pad.y)
            elements.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#000" stroke="#fff" stroke-width="2"/>')
            elements.append(text(x if pad.id!="C30.2" else x+18,y+28,pad.id,18,"#fff",
                                 "middle" if pad.id!="C30.2" else "end"))
    for i,color in enumerate(fillscale):
        elements.append(f'<rect x="{24+73*i}" y="575" width="73" height="16" fill="{color}"/>')
    for i,level in enumerate(levels):
        elements.append(text(24+73*(i+1),617,f"{level:g}",16,"#d2e1ee","middle"))
    elements.append(text(607,617,"nW",17,"#d2e1ee","end"))
    region = box(146.,74.,164.,89.)
    elements += ['<g transform="translate(666 97) scale(30) translate(-146 -74)">',
                 svg_path(fills(board)["In6.Cu","GND"].intersection(region),"#225581","#80bdf2",.034)]
    for pad in board.pads():
        if pad.ref=="J1111" and not pad.number:
            elements.append(svg_path(pad.geom.intersection(region),"#445263","#b9c6d4",.06))
        if pad.id=="R501.1":
            elements.append(svg_path(pad.geom,"#ffb04d","#f6be73",.05))
            elements.append(f'<circle cx="{pad.x}" cy="{pad.y}" r=".4" fill="#000"/>')
    elements.append('</g>')
    g = rows["section"]
    x = 666+30*(g["x_mm"]-146)
    a,b = [97+30*(y-74) for y in g["In6_y_mm"]]
    elements += ['<rect x="666" y="97" width="540" height="450" stroke="#89b8d0" fill="none"/>',
        f'<path d="M{x} {a}V{b} M{x-15} {a}h30 M{x-15} {b}h30" stroke="#fff" stroke-width="2.5"/>',
        text(x+19,(a+b)/2+6,"1.624 mm",21),text(x+31,166,"J1111 slot",19,"#dfe9f5"),
        text(x-25,496,"R501.1",20,"#ffb04d","end"),
        text(666,585,"Section at X 155.105 mm",21),
        text(666,615,"No In1.Cu ground at this section.",18,"#bed5e3"),'</svg>']
    return "\n".join(elements)+"\n"


if __name__=="__main__":
    args = parser().parse_args()
    with pair(args) as (a,b):
        assert sha(a)==BASE and sha(b)==read(RESULT/"checks.json")["audit"]["board_hash"]
        board = load_board(b)
        data,delta = analyze(load_board(a),board)
        picture = diagram(data,delta,board)
    receipt,image = RESULT/"ground-neck.json",RESULT/"ground-loss.svg"
    if args.record:
        save(receipt,data)
        image.write_text(picture)
    assert read(receipt)==data and image.read_text()==picture
    print("hv_neck.py  /  2 mm foil bin",data["largest_foil_increase"],data["section"])

