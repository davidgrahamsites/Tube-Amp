"""Measure the printed scale bars and speaker hole pattern directly in the A4 PDF."""
from hashlib import sha256
import json
import math
from pathlib import Path

import pymupdf

MODULE = Path(__file__).resolve().parents[1]
REVIEW = MODULE / "review"
MM_PER_POINT = 25.4 / 72


def read_sheet(page, expected_center_y_mm, speaker, source_patterns):
    paths = page.get_drawings()
    bars = []
    holes = []
    measured_positions = set()
    for path in paths:
        bounds = path["rect"]
        width, height = bounds.width * MM_PER_POINT, bounds.height * MM_PER_POINT
        cx = (bounds.x0 + bounds.x1) * MM_PER_POINT / 2
        cy = (bounds.y0 + bounds.y1) * MM_PER_POINT / 2
        for item in path["items"]:
            if item[0] == "l":
                dx = abs(item[1].x - item[2].x) * MM_PER_POINT
                dy = abs(item[1].y - item[2].y) * MM_PER_POINT
                if max(dx, dy) > 99 and max(dx, dy) < 101 and min(dx, dy) < .02:
                    bars.append(("horizontal" if dx > dy else "vertical", max(dx,dy)))
        if all(item[0] == "c" for item in path["items"]) and abs(width - speaker["speaker_hole_diameter_mm"]) < .08:
            if abs(width - height) > .05:
                raise ValueError("Printed frame hole is distorted")
            holes.append(2 * math.hypot(cx - 148.5, cy - expected_center_y_mm))
        for name, offset in source_patterns.items():
            if abs(abs(cx - 148.5) - offset) < .08 and abs(abs(cy - expected_center_y_mm) - offset) < .08:
                measured_positions.add((name, 1 if cx > 148.5 else -1))
    if {axis for axis, _ in bars} != {"horizontal","vertical"} or len(bars) != 2:
        raise ValueError("Expected two independent 100 mm scale bars per sheet")
    if max(abs(length - 100) for _, length in bars) > .1:
        raise ValueError("Print scale differs from 100 mm")
    if len(holes) != 4 or max(abs(d - speaker["speaker_hole_bcd_mm"]) for d in holes) > .12:
        raise ValueError("Printed speaker bolt circle differs from registration geometry")
    if len(measured_positions) != 4:
        raise ValueError("Expected both cabinet corner marks on both sides")
    return {"bars_mm": dict(bars), "frame_hole_bcd_mm": holes,
            "cabinet_marks_verified": len(measured_positions)}


def main():
    source = MODULE / "fit-register.json"
    data = json.loads(source.read_text())
    speaker = data["speaker_adapter_option"]
    cabinet = data["cabinet"]["user_measurements"]
    patterns = {"diagonal": cabinet["C1_opposite_hole_centres_mm"] / math.sqrt(8),
                "side": cabinet["speaker_top_adjacent_centres_mm"] / 2}
    pdf = REVIEW / "speaker-adapter-fit.pdf"
    with pymupdf.open(pdf) as doc:
        if len(doc) != 3 or "Mounting holes." not in doc[0].get_text():
            raise ValueError("Expected one brief followed by two overlay sheets")
        for page in doc:
            if abs(page.rect.width * MM_PER_POINT - 297) > .3 or abs(page.rect.height * MM_PER_POINT - 210) > .3:
                raise ValueError("Expected A4 landscape")
        sheets = {name: read_sheet(doc[i], cy, speaker, patterns)
                  for i, name, cy in [(1,"upper",148),(2,"lower",37)]}
    receipt = {"checkpoint": "CB-453", "physical_fit_verified": False,
               "pdf_sha256": sha256(pdf.read_bytes()).hexdigest(), "sheets": sheets}
    (REVIEW / "speaker-adapter-print-checks.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("Both PDF sheets passed scale, driver-hole and cabinet-mark checks.")


if __name__ == "__main__":
    main()
