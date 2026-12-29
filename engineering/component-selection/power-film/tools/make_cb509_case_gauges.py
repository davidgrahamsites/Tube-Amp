"""Make one full-scale cut-and-fold capacitor body per sheet from manufacturer dimensions."""
from html import escape
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

MODULE = Path(__file__).resolve().parents[1]
OUTPUT = MODULE / "results"
STEM = "cb509-capacitor-case-gauges"
PAPERS = {"A4": (210, 297), "Letter": (215.9, 279.4)}
SVG = 'xmlns="http://www.w3.org/2000/svg"'
WIDTH, HEIGHT = 190, 253  # Common printable area in mm.


def cases():
    panasonic = json.loads((MODULE / "panasonic-contract.json").read_text())
    crc = json.loads((MODULE.parent / "fc6136-fit-contract.json").read_text())
    faratronic = json.loads((MODULE / "faratronic-contract.json").read_text())
    for name, record, nominal, citation in [
        ("Panasonic", panasonic, "body_nominal_L_W_H_mm", "Panasonic EZPV, revision R9, pp. 2–3."),
        ("CRC", crc, "body_nominal_W_T_H_mm", "CRC drawing 26124D02, p. 1."),
        ("Faratronic", faratronic, "body_nominal_L_W_H_mm", "Faratronic C3D, 600 V package table, p. 4.")]:
        maximum = tuple(n+t for n,t in zip(record[nominal],record["body_tolerance_plus_minus_mm"]))
        yield name, record["mpn"], maximum, citation



def text(x, y, value, size=3.4, anchor="start", bold=False):
    weight = ' font-weight="bold"' if bold else ""
    return f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" text-anchor="{anchor}"{weight}>{escape(value)}</text>'


def path(points, dashed=False):
    commands = "M" + " L".join(f"{x:g},{y:g}" for x,y in points)
    dash = ' stroke-dasharray="2 1.3"' if dashed else ""
    return f'<path d="{commands}" fill="none" stroke="black" stroke-width=".30"{dash}/>'


def artwork(case):
    name, part, (length, width, height), source = case
    dims = " × ".join(f"{n:g}" for n in (length,width,height)) + " mm"
    img = ['<g font-family="Arial, sans-serif" fill="black">', text(2, 7, "RENEGADE   /   CABINET FIT CHECK", 3.4, bold=True),
           text(2,16,f"{name}   {part}",6.3,bold=True), text(2,23.5,f"Maximum case   {dims}   •   length × width × height",3.8),
           text(2,30,"Print at 100% / Actual size. Switch off Fit to page. Check both 50 mm marks before cutting."),
           text(2,35,"Thin paper works best. Cut the solid outline. Fold every dashed line away from you, printed face outside.")]
    left, right, y = 49, 49+height, 41
    # The four walls wrap length–width–length–width. Glue flaps fold inside.
    for i, depth in enumerate((length,width,length,width)):
        bottom = y+depth
        for x, side in ((left,-1),(right,1)):
            extension = width if i == 0 else 6
            offset = x + side*extension
            chamfer = 0 if i == 0 else 2
            img += [path([(x,y),(offset,y+chamfer),(offset,bottom-chamfer),(x,bottom)]),
                    path([(x,y),(x,bottom)],dashed=True)]
            if i == 0:
                label = "TOP" if side == -1 else "BASE"
                img.append(text((x+offset)/2, y+depth/2, label,3.6,"middle",True))
        img.append(path([(left,y),(right,y)],dashed=(i>0)))
        cx,cy=(left+right)/2,(y+bottom)/2
        if i in (0,2):
            img += [text(cx,cy-4,name,3.7,"middle",True),text(cx,cy+2,part,3.1,"middle"),
                    text(cx,cy+8,dims,3.0,"middle")]
        else:
            img.append(text(cx,cy,"END",3.2,"middle"))
        y=bottom
    img += [path([(left,y),(right,y)],dashed=True),path([(left,y),(left+2,y+7),(right-2,y+7),(right,y)]),
            text((left+right)/2,y+4.8,"TAPE INSIDE",2.7,"middle")]
    # Separate orthogonal 50 mm centerline gauges with end ticks.
    img += [text(120,112,"Check with a ruler",4.1,bold=True),
            path([(124,171),(174,171)]),path([(124,169.5),(124,172.5)]),path([(174,169.5),(174,172.5)]),
            path([(178,119),(178,169)]),path([(176.5,119),(179.5,119)]),path([(176.5,169),(179.5,169)]),
            text(149,168,"50 mm",3.3,"middle"),text(175,145,"50 mm",3.3,"end"),
            text(120,182,"Assemble one case",4,bold=True)]
    for i,line in enumerate(("Tape the marked seam inside.", "Fold the six small end tabs in.",
                             "Close the top and base. Tape edges.", "Measure the folded case on all axes.")):
        img.append(text(120,189+5*i,line,3.3))
    img.append(text(120,216,"Try four in the cabinet",4,bold=True))
    for i,line in enumerate(("Print four copies of one model.", "Set them together in the empty cabinet.",
                             "Try the rear cover and service access.")):
        img.append(text(120,223+5*i,line,3.2))
    img += [text(2,245,"Body only. Allow extra space for leads, supports, wiring, insulation, cooling and removing parts.",3.3),
            text(2,251,source,2.9), '</g>']
    return "".join(img)


def drawing(case, sheet):
    w,h=sheet
    dx,dy=(w-WIDTH)/2,(h-HEIGHT)/2
    return (f'<svg {SVG} width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}" role="img">'
            f'<title>{escape(case[0]+" "+case[1])} full-size paper body</title>'
            f'<g transform="translate({dx:g} {dy:g})">{artwork(case)}</g></svg>')


def publish():
    items = list(cases())
    doc = ['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Full-size filter capacitor cases · Renegade cabinet</title><style>
*{box-sizing:border-box}body{background:#e6e8e5;color:#182225;font:16px/1.5 system-ui,sans-serif;margin:0}
header,section{max-width:820px;margin:24px auto;padding:20px}header h1{line-height:1.15;font-size:2.1rem}a{color:#1a5464}
nav{display:flex;flex-wrap:wrap;gap:16px;align-items:center}button{border:1px solid #697c80;background:#fff;color:#12282e;padding:8px 13px;border-radius:4px;cursor:pointer}
section{background:white}section svg{display:block;width:100%;height:auto}section button{margin-bottom:8px}
@page{size:auto;margin:10mm}@media print{html,body{background:white;margin:0}header,button{display:none}section{width:190mm;height:253mm;padding:0;margin:0 auto;break-inside:avoid;break-after:page;box-shadow:none}section:last-child{break-after:auto}section svg{width:190mm;height:253mm}
body[data-only] section{display:none}body[data-only="0"] section[data-page="0"],body[data-only="1"] section[data-page="1"],body[data-only="2"] section[data-page="2"]{display:block;break-after:auto}}
</style><header><h1>Full-size filter capacitor cases</h1><p>Fold one paper case to try a position. Fold four copies of one model to check the filter group, the rear cover and room to work. Each sheet shows the largest case dimensions from the part drawing. The paper represents only the case.</p>
<nav><button onclick="printSheets()">Print all three sheets</button>''']
    for paper in PAPERS:
        doc.append(f'<a href="{STEM}-{paper.lower()}.pdf">PDF for printing · {paper}</a>')
    doc.append('</nav></header><main>')
    for n,case in enumerate(items):
        doc.append(f'<section data-page="{n}"><button onclick="printSheets({n})">Print {case[0]} only</button>{drawing(case,(WIDTH,HEIGHT))}</section>')
    doc.append('''</main><script>function printSheets(i){if(i===undefined)delete document.body.dataset.only;else document.body.dataset.only=String(i);window.print()}window.addEventListener("afterprint",()=>delete document.body.dataset.only);</script></html>''')
    (OUTPUT / f"{STEM}.html").write_text("\n".join(doc))
    with TemporaryDirectory() as scratch:
        for paper,sheet in PAPERS.items():
            pages=[]
            for case in items:
                name=Path(scratch) / f"{case[0]}.svg"
                name.write_text(drawing(case,sheet))
                pages.append(name)
            subprocess.run(["rsvg-convert","-f","pdf","-o",OUTPUT / f"{STEM}-{paper.lower()}.pdf",*pages],check=True)


if __name__ == "__main__":
    publish()
