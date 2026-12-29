"""Render published schematic geometry and board layers on opaque black."""

import sys
import subprocess
from lxml import etree as ET
from figure_sources import ROOT, FIGURES

sys.path.insert(0, str(ROOT / "docs/engineering-reader/tools"))
from schematic_display import SVG, black_field, recolor, schematic_svg

LAYERS = {
    "#4d7fc4": "#589eff",
    "#c83434": "#ff6068",
    "#f2eda1": "#fff188",
    "#ff26e2": "#ff63e8",
    "#d0d2cd": "#d8dbea",
}
PLACEMENT = {
    "#faf8f1": "#000000",
    "#183331": "#f4f7fa",
    "#31504c": "#c6dfdb",
    "#e8e5d9": "#0b1517",
    "#384f4a": "#a9d3c6",
    "#8cbaaa": "#142a25",
    "#93aebf": "#172b3a",
    "#775e93": "#35253d",
    "#aa9cbb": "#271c32",
    "#496d65": "#76cdbd",
    "#d2e5dc": "#1f453f",
    "#e5cee6": "#532e5c",
    "#fff1c7": "#554327",
    "#c69c6a": "#e8bf8c",
    "#805e45": "#e4ac87",
}


def schematic_png(page, region, output, maxw=1750, maxh=1350):
    scale = min(4.0, maxw / region.width, maxh / region.height)
    subprocess.run(
        [
            "rsvg-convert",
            "--width",
            str(round(region.width * scale)),
            "--height",
            str(round(region.height * scale)),
            "--background-color",
            "#000000",
            "-o",
            str(output),
        ],
        input=schematic_svg(page, region),
        check=True,
    )


def dark_board(source, output, *, placement=False, crop=None):
    text = source.read_text()
    palette = dict(LAYERS)
    if placement:
        palette.update(PLACEMENT)
    root = ET.fromstring(recolor(text, palette).encode())
    bounds = tuple(map(float, root.get("viewBox").replace(",", " ").split()))
    if crop is not None:
        # KiCad uses millimetres as SVG user units. Preserve every path and
        # frame the published board outline with room for its outside stroke.
        bounds = crop
        for group in root.iter(SVG + "g"):
            style = group.get("style", "")
            if "stroke:#ff63e8;" in style or "stroke:#d8dbea;" in style:
                group.set("style", style.replace("stroke-width:0.0500;", "stroke-width:0.1800;"))
        root.set("viewBox", " ".join(map(str, bounds)))
        root.set("width", f"{bounds[2] * 6}px")
        root.set("height", f"{bounds[3] * 6}px")
    root.set("style", root.get("style", "") + ";background-color:#000000")
    black_field(root, bounds)
    if placement:
        root.set("fill", "#f5f6fa")
    output.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))


PCB = {
    "main-layout": "engineering/whole-amp/pcb-measured-r/review/Main-audit.svg",
    "reverb-layout": "engineering/whole-amp/three-board-layout/review/reverb-copper.svg",
    "board": "engineering/whole-amp/three-board-layout/review/placement.svg",
    "reverb-header": "engineering/whole-amp/harness-integration/results/reverb-connector-candidate/board.svg",
    "legacy-r605-board": "engineering/whole-amp/pcb-measured-r/r605-package/results/board.svg",
    "legacy-by255-board": "engineering/whole-amp/pcb-measured-r/rectifier-package/results/after/board.svg",
}


def render_boards():
    for key, source in PCB.items():
        # The R605 source is a 160 × 100 mm board plotted at the corner of A4.
        crop = (-3, -3, 166, 106) if key == "legacy-r605-board" else None
        dark_board(ROOT / source, FIGURES / (key + ".svg"), placement=key == "board", crop=crop)
