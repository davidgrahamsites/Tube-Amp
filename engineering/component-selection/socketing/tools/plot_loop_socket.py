"""Draw the U901 socket, pads and adjoining courtyards from the KiCad overlay."""
import json
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1] / "results"
fit = json.loads((ROOT / "loop-socket-fit.json").read_text())["U901_TE_overlay"]
courts = fit["courtyard_polygons_mm"]
svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="76 71.5 25 20.5",
                 role="img", **{"aria-labelledby": "title desc"})
ET.SubElement(svg, "title", id="title").text = "TE DIP-8 socket at the U901 return amplifier"
ET.SubElement(svg, "desc", id="desc").text = "The limiting courtyard clearance is 0.070 mm to C904. The eight pin centers coincide."
ET.SubElement(svg, "rect", x="76", y="71.5", width="25", height="20.5", fill="#000")


def line(points, stroke, fill):
    ET.SubElement(svg, "polygon", points=" ".join(f"{x},{y}" for x,y in points),
                  fill=fill, stroke=stroke, **{"stroke-width": ".07"})


def label(x, y, words, color, size=".62"):
    ET.SubElement(svg, "text", x=str(x), y=str(y), fill=color, **{
        "font-family":"system-ui,sans-serif", "font-size":size, "text-anchor":"middle"
    }).text = words


for ref, points in courts["nearby"].items():
    line(points, "#9da6ac", "#212529")
    x = max(78, sum(p[0] for p in points)/len(points))
    label(x, sum(p[1] for p in points)/len(points)+.24, ref, "#fff")
line(courts["candidate"], "#7addb3", "#112b24")
for number, (x,y) in fit["pads_mm"].items():
    ET.SubElement(svg, "circle", cx=str(x), cy=str(y), r=".8", fill="#deba6b")
    ET.SubElement(svg, "circle", cx=str(x), cy=str(y), r=".5", fill="#000")
    label(x, y+.2, number, "#fff", ".50")
label(88.81,81.8,"U901","#b3f9dd",".9")
label(88.81,83,"TE DIP-8","#b3f9dd")
ET.ElementTree(svg).write(ROOT / "loop-socket-fit.svg", encoding="utf-8", xml_declaration=True)
