"""Draw a black, scaled plan directly from the checked native footprint envelopes."""
from html import escape
import sys
from xml.etree import ElementTree as ET

from mechanical import D, OUT, BOARD, TARGET, adapter, read, sha


def plan(parts, proof, bounds, highlights, labels, title, width):
    x0, y0, x1, y1 = bounds
    scale = width / (x1-x0)
    height = round((y1-y0)*scale)
    nodes = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
             f'role="img" aria-label="{escape(title)}">',
             f'<title>{escape(title)}</title>',
             '<rect width="100%" height="100%" fill="#000"/>',
             '<style>text{font-family:Arial,sans-serif;font-weight:700;paint-order:stroke;'
             'stroke:#000;stroke-width:3.7px;stroke-linejoin:round}</style>']

    def at(x, y):
        return (x-x0)*scale, (y-y0)*scale

    def rect(b, fill, stroke, w, dash="none"):
        a, c = at(b[0], b[1])
        e, f = at(b[2], b[3])
        if e < 0 or f < 0 or a > width or c > height:
            return
        nodes.append(f'<rect x="{a:.2f}" y="{c:.2f}" width="{e-a:.2f}" height="{f-c:.2f}" '
                     f'fill="{fill}" stroke="{stroke}" stroke-width="{w}" stroke-dasharray="{dash}"/>')

    def text(x, y, phrase, color, size=17, rotate=0):
        a, c = at(x, y)
        nodes.append(f'<text transform="translate({a:.2f} {c:.2f}) rotate({rotate})" font-size="{size}" '
                     f'text-anchor="middle" dominant-baseline="central" fill="{color}">{escape(phrase)}</text>')

    p = {r: z["continuous_sweep"] for r, z in proof["phoenix"].items()}
    p.update({r: z["projection"] for r, z in proof["jst"].items()})
    body = {r: z["body"] for r, z in parts.items() if z["body"]}
    body.update({r: z["max_body"] for r, z in proof["resistors"].items()})
    for r, area in body.items():
        if r not in highlights:
            rect(area, "#0e151c", "#425160", 1.25)
    for r in highlights:
        if r in p:
            rect(p[r], "#07262e", "#6cdcfb", 2.3, "7 4")
            rect(body[r], "none", "#5194aa", 1.1)
        else:
            rect(body[r], "#352215", "#ffb36a", 2.0)
    for r in proof["slots"]:
        if r in highlights:
            for slot in proof["slots"][r]:
                a, b, e, f = slot["shape_bounds"]
                x, y = at(a, b)
                radius = slot["width"]*scale/2
                nodes.append(f'<rect x="{x:.2f}" y="{y:.2f}" rx="{radius:.2f}" '
                             f'width="{(e-a)*scale:.2f}" height="{(f-b)*scale:.2f}" fill="none" '
                             f'stroke="#9fc0d0" stroke-width="0.9"/>')
    for r in highlights:
        if r in proof["resistors"]:
            for x, y in proof["resistors"][r]["xy"]:
                a, c = at(x, y)
                nodes.append(f'<circle cx="{a:.2f}" cy="{c:.2f}" r="{1.12*scale:.2f}" '
                             f'fill="#000" stroke="#ffcc83" stroke-width="{0.45*scale:.2f}"/>')
        if r not in labels:
            continue
        x, y, size, turn = labels[r]
        text(x, y, r, "#acf1ff" if r in p else "#ffdfb5", size, turn)
    nodes.append("</svg>")
    result = "\n".join(nodes) + "\n"
    assert ET.fromstring(result).tag.endswith("svg")
    return result


def draw(board, proof):
    assert proof["candidate"] == sha(board)
    parts = adapter.footprints(board.read_text())
    return {
        "resistor-fit.svg": plan(parts, proof, (269, 34, 390, 102),
            ("J1112", "JP026", "R220", "R229", "JC032", "JC033", "JC034", "R802", "R803", "R804"),
            {"R803": (379, 70, 23, -90), "R804": (306.15, 78.5, 23, 0),
             "R802": (351.9, 51.4, 17, 0), "JP026": (294.4, 47.2, 18, 0),
             "JC033": (345.9, 62.5, 15, -90), "JC032": (355, 61.45, 15, -90),
             "JC034": (363.2, 87.5, 15, 0), "J1112": (317.4, 41.75, 14, -90)},
            "Power resistor bodies, hole centers and mating sweeps", 970),
        "plug-fit.svg": plan(parts, proof, (245, 33, 305, 92),
            ("J1104", "JP026", "JP027", "C27", "D441", "D442"),
            {"C27": (283.2, 57.25, 18, 0), "J1104": (267, 52, 20, -90),
             "JP026": (294.4, 47.2, 19, 0), "JP027": (251.4, 78, 19, -90),
             "D441": (278, 47.5, 13, 0), "D442": (273.6, 56.2, 13, -90)},
            "Bias header, backup supply and capacitor fit", 620),
        "film-fit.svg": plan(parts, proof, (101, 45, 156, 99),
            ("J1105", "C26", "J1110", "J1111", "JP024", "JP025"),
            {"C26": (112, 53.5, 22, 0), "J1105": (127.75, 69.7, 18, 0),
             "J1110": (131.5, 90, 17, 0), "J1111": (151.3, 74, 18, 0),
             "JP024": (137, 50, 17, 0)},
            "Film capacitor, isolation slot and plate connector", 620)
    }


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in (["--check"], ["--write"])
    items = draw(OUT / BOARD, read(TARGET))
    for name, content in items.items():
        if sys.argv[1] == "--write":
            (D / name).write_text(content)
        assert (D / name).read_text() == content
    print("outline.py", len(items), "native drawing projections")
