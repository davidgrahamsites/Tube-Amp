"""Plot two scaled BRK_OUT routes from the preserved KiCad geometry and change receipt."""
import sys
from xml.etree.ElementTree import fromstring

from width import LAYOUT, HERE, ROOT, BOARD, EVIDENCE, BASE, sha, read

sys.path.insert(0, str(LAYOUT / "board-fit"))
from native import footprints


def draw(proof):
    assert proof["parent"] == sha(ROOT / BOARD) == BASE
    parts = footprints((ROOT / BOARD).read_text())
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 550" role="img" '
           'aria-label="The BRK_OUT route starts at the original via and reaches R803 directly.">',
           '<title>Compare BRK_OUT between U210 and R803</title>',
           '<rect width="1040" height="550" fill="black"/>',
           '<style>text{font-family:Arial,sans-serif;font-size:18px;font-weight:bold;'
           'paint-order:stroke;stroke:black;stroke-width:4;stroke-linejoin:round}</style>']
    scale = 15

    def xy(x, y):
        return (x-318)*scale, (y-37)*scale

    def text(x, y, label, color="#eaf1fa"):
        u, v = xy(x, y)
        out.append(f'<text x="{u:.1f}" y="{v:.1f}" fill="{color}" text-anchor="middle">{label}</text>')

    def trace(points, width, color, dash="none"):
        pts = " ".join("%.2f,%.2f" % xy(*p) for p in points)
        out.append(f'<polyline points="{pts}" stroke="{color}" fill="none" '
                   f'stroke-linejoin="round" stroke-linecap="round" stroke-width="{width*scale}" '
                   f'stroke-dasharray="{dash}"/>')

    def node(x, y, radius=0.64):
        u, v = xy(x, y)
        out.append(f'<circle cx="{u:.1f}" cy="{v:.1f}" r="{radius*scale:.1f}" '
                   'fill="black" stroke="#ffd595" stroke-width="3"/>')

    for key in ["R802", "JC032", "JC033", "C221", "R803", "U210"]:
        x, y, u, v = parts[key]["body"]
        a, b = xy(x, y)
        out.append(f'<rect x="{a:.1f}" y="{b:.1f}" width="{(u-x)*scale:.1f}" '
                   f'height="{(v-y)*scale:.1f}" fill="#0d171f" stroke="#526a79" stroke-width="1.3"/>')
    for layer, width, points in proof["changed"]:
        trace(points, width, "#106d84" if layer == "In3" else "#af771e")
        trace(points, 0.14, "#a6eaff" if layer == "In3" else "#ffe6c5")
    for layer, _, points in proof["original"]:
        if layer == "In3":
            trace(points, .26, "#ff8870", "8 7")
    trace([(329.5, 58.75), (330.125, 58.125), (331.4, 58.125)], .3, "#fff3c6")
    for x, y, radius in [(329.5,58.75,.475),(326.6,58.7,.8),(379,42,1.25)]:
        node(x, y, radius)
    text(333.8, 55.95, "U210")
    text(326.6, 62.25, "C221")
    text(379, 39.6, "R803.1")
    text(351.9, 51.85, "R802")
    text(345.9, 63.55, "JC033")
    text(355, 61.3, "JC032")
    text(348.1, 68.1, "5.00 mm  /  In3", "#d4faff")
    text(332.9, 60.0, "2.10", "#d4faff")
    text(325.8, 54.5, "1.20  /  In5", "#ffcf8e")
    trace([(325.8,55),(325.8,56.1),(327.8,58.1)], .08, "#ffcf8e")
    text(370.6, 64.8, "Old route", "#ffad98")
    trace([(369.8,63.3),(368.8,63.3)], .1, "#ffad98")
    text(354, 72.1, "Original via and holes retained")
    out.append("</svg>")
    svg = "\n".join(out) + "\n"
    assert fromstring(svg).tag.endswith("svg")
    return svg


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in (["--check"], ["--write"])
    name = HERE / "feed.svg"
    content = draw(read(EVIDENCE / "screen.json"))
    if sys.argv[1] == "--write":
        name.write_text(content)
    assert name.read_text() == content
