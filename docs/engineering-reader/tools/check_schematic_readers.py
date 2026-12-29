"""Confirm that each full KiCad sheet can be read offline on an opaque black field."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess

from bs4 import BeautifulSoup
from lxml import etree
from PIL import Image
import pymupdf

ROOT = Path(__file__).resolve().parents[3]
REVIEW = ROOT / "engineering/whole-amp/three-board-layout/review"
DRAWINGS = (
    REVIEW / "Renegade-PowerControl-schematics.pdf",
    REVIEW / "Renegade-Main-schematics.pdf",
    REVIEW / "main-effects-loop.pdf",
    ROOT / "engineering/updated-schematic/validation/Renegade_220V_Reverb.pdf",
)


def check_drawing(pdf):
    reader = BeautifulSoup(pdf.with_suffix(".html").read_bytes(), "html.parser")
    assert reader.find("meta", attrs={"name": "source-pdf-sha256"})["content"] == sha256(pdf.read_bytes()).hexdigest(), pdf
    images = reader.select(".sheet.circuit img")
    with pymupdf.open(pdf) as document:
        assert len(images) == len(document), pdf
    for number, image in enumerate(images, 1):
        section = reader.select_one(f"#sheet-{number}")
        assert section.select_one("details pre").get_text(strip=True) and section.img is image, (pdf, number)
        svg = b64decode(image["src"].split(",", 1)[1], validate=True)
        field = etree.fromstring(svg)[0]
        assert field.tag.endswith("}rect") and field.get("fill") == "#000000", (pdf, number)
        raster = subprocess.check_output(["rsvg-convert", "-w", "1180"], input=svg)
        with Image.open(BytesIO(raster)) as raw:
            rgba = raw.convert("RGBA")
            # Fractional SVG heights can antialias the last edge pixel.
            inside = rgba.crop((1, 1, rgba.width - 1, rgba.height - 1))
            assert inside.getextrema()[3] == (255, 255), (pdf, number)
            assert rgba.getpixel((0, 0))[:3] == rgba.getpixel((rgba.width-1, rgba.height-1))[:3] == (0, 0, 0), (pdf, number)
            assert sum(inside.convert("L").histogram()[90:]) > 250, (pdf, number)
    return len(images)


if __name__ == "__main__":
    counts = {pdf.stem: check_drawing(pdf) for pdf in DRAWINGS}
    print(f"{sum(counts.values())} complete black-background sheets verified across {len(counts)} readers.")
