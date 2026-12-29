"""Render a KiCad PDF sheet or crop with the same pen colors on opaque black."""
import math
import re
from lxml import etree as ET

SVG = "{http://www.w3.org/2000/svg}"
SCHEMATIC = {
    "#f5f4ef": "#000000",
    "#ffffff": "#000000",
    "#000000": "#f5f6fa",
    "#840000": "#ff78ba",
    "#a90000": "#ffb86b",
    "#0000c2": "#90bfff",
    "#000084": "#9bbdff",
    "#006464": "#fff28a",
    "#009600": "#48ef9c",
    "#ffffc2": "#342640",
}


def recolor(svg, palette):
    return re.sub(r"#[a-fA-F0-9]{6}\b", lambda m: palette.get(m[0].lower(), m[0]), svg)


def black_field(root, bounds):
    x, y, w, h = bounds
    rect = ET.Element(
        SVG + "rect", x=str(x), y=str(y), width=str(w), height=str(h), fill="#000000"
    )
    root.insert(0, rect)


def schematic_svg(page, region):
    root = ET.fromstring(
        recolor(page.get_svg_image(text_as_path=True), SCHEMATIC).encode()
    )
    # The issued KiCad PDFs draw some nets as device hairlines. At SVG scale
    # those can be less than a thousandth of a pixel. Keep the source path
    # and apply a readable pen width in page points before rasterization.
    for path in root.iter(SVG + "path"):
        matrix = re.fullmatch(r"matrix\(([^)]+)\)", path.get("transform", ""))
        pen = path.get("stroke-width")
        if matrix and pen and path.get("stroke") not in (None, "none"):
            a, b, *_ = map(float, re.split(r"[,\s]+", matrix[1]))
            scale = math.hypot(a, b)
            if scale and float(pen) * scale < 0.05:
                path.set("stroke-width", str(0.48 / scale))
    bounds = (region.x0, region.y0, region.width, region.height)
    root.set("viewBox", " ".join(str(x) for x in bounds))
    root.set("width", str(region.width))
    root.set("height", str(region.height))
    root.set("fill", "#f5f6fa")
    black_field(root, bounds)
    return ET.tostring(root, encoding="utf-8")
