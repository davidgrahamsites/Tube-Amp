"""Make readable raster excerpts of published KiCad sheets without changing native CAD."""

import pymupdf
from figure_sources import ROOT, FIGURES, SHEETS
from journal_cad_art import schematic_png, render_boards


def main():
    for key, (source, page_num, _) in SHEETS.items():
        with pymupdf.open(ROOT / source) as doc:
            page = doc[page_num - 1]
            width, height = page.rect.width, page.rect.height
            # Crop the drawing field. Full issued sheets, including titles
            # and border zones, stay linked in every journal caption.
            frame = pymupdf.Rect(
                0.032 * width, 0.06 * height, 0.975 * width, 0.93 * height
            )
            rects = []
            for draw in page.get_drawings():
                r = draw["rect"]
                if frame.contains(r) and not (
                    r.x0 > 0.60 * width and r.y0 > 0.845 * height
                ):
                    rects.append(r)
            for word in page.get_text("words"):
                r = pymupdf.Rect(word[:4])
                if frame.contains(r) and not (
                    r.x0 > 0.60 * width and r.y0 > 0.845 * height
                ):
                    rects.append(r)
            if not rects:
                raise ValueError(source)
            region = (
                pymupdf.Rect(
                    min(r.x0 for r in rects) - 8,
                    min(r.y0 for r in rects) - 8,
                    max(r.x1 for r in rects) + 8,
                    max(r.y1 for r in rects) + 8,
                )
                & page.rect
            )
            schematic_png(page, region, FIGURES / (key + ".png"))
    render_boards()


if __name__ == "__main__":
    main()
