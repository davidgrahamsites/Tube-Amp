"""Create a full-size two-sheet speaker fit overlay from the mechanical register."""
import json
import math
from pathlib import Path
from string import Template

MODULE = Path(__file__).resolve().parents[1]
REVIEW = MODULE / "review"
TEAL = "#006465"
RUST = "#924016"


def ink_line(x1, y1, x2, y2, attrs=""):
    return f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" {attrs}/>'


def cross(x, y, r=2.4):
    return ink_line(x-r, y, x+r, y) + ink_line(x, y-r, x, y+r)


def paper(speaker, upper, aperture, diagonal, side):
    """Draw one A4 landscape half. Both sheets use identical scale and centreline."""
    center_y = 148 if upper else 37
    sign = -1 if upper else 1
    lo, hi = (-142, 4) if upper else (-4, 142)
    label = "Upper" if upper else "Lower"
    ys = 22 if upper else 169
    outlines = []
    for diameter, color, dash in [(aperture, "#222", "3 1.2"), (speaker["frame_diameter_mm"], TEAL, ""),
                                 (speaker["cutout_diameter_mm"], RUST, "1 .9")]:
        outlines.append(f'<circle r="{diameter/2}" stroke="{color}" stroke-dasharray="{dash}"/>')
    for n in range(8):
        a = math.radians(22.5 + 45*n)
        r = speaker["speaker_hole_bcd_mm"] / 2
        outlines.append(f'<circle cx="{r*math.cos(a):.5f}" cy="{r*math.sin(a):.5f}" r="{speaker["speaker_hole_diameter_mm"]/2}" stroke="{TEAL}"/>')
    for sx in (-1, 1):
        for sy in (-1, 1):
            offset = diagonal / (2*math.sqrt(2))
            outlines.append(f'<g stroke="#111">{cross(sx*offset,sy*offset)}</g>')
            outlines.append(f'<rect x="{sx*side/2-1.4:g}" y="{sy*side/2-1.4:g}" width="2.8" height="2.8" stroke="{RUST}"/>')
    outlines.append(ink_line(-137,0,137,0,'stroke="#333" stroke-dasharray="1.1 1.2"'))
    for x in (-80,0,80):
        outlines.append(f'<g stroke="#000">{cross(x,0,3)}</g>')
    sx = 12
    check_y = 23 if upper else 62
    ybar = 183
    note = "Trim this sheet at the dotted horizontal centreline." if upper else "Keep this sheet whole. Align the three centreline crosses."
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 297 210" width="297mm" height="210mm" role="img" aria-label="{label} half of the full-size speaker comparison overlay">
<defs><clipPath id="clip-{label}"><rect x="-137" y="{lo}" width="274" height="{hi-lo}"/></clipPath></defs>
<rect width="297" height="210" fill="white"/>
<g transform="translate(148.5 {center_y})" clip-path="url(#clip-{label})" fill="none" stroke-width=".4">{"".join(outlines)}</g>
<g fill="#182c2d" font-family="Arial,sans-serif">
<text x="22" y="{ys}" font-size="4.6" font-weight="bold">{label} half</text>
<text x="148.5" y="{center_y+sign*8}" text-anchor="middle" font-size="3.4">Aperture centre · rear view</text>
<text x="18" y="198" font-size="3.6">{note}</text>
<text x="194" y="198" font-size="3.4">Fit comparison only · CB-453</text></g>
<g stroke="#111" stroke-width=".4" fill="none">{ink_line(60,ybar,160,ybar)}{ink_line(60,ybar-1.5,60,ybar+1.5)}{ink_line(160,ybar-1.5,160,ybar+1.5)}
{ink_line(sx,check_y,sx,check_y+100)}{ink_line(sx-1.4,check_y,sx+1.4,check_y)}{ink_line(sx-1.4,check_y+100,sx+1.4,check_y+100)}</g>
<g fill="#111" font-size="3.4" font-family="Arial,sans-serif"><text x="110" y="{ybar+5}" text-anchor="middle">100 mm horizontal</text><text transform="translate(9 {check_y+50}) rotate(-90)" text-anchor="middle">100 mm vertical</text></g></svg>'''


def overview(upper, lower):
    # Separate viewports crop the paper furniture. Both share one output scale.
    src = []
    for y, sheet, cy, top in [(0, upper, 148, -137), (137, lower, 37, 0)]:
        start = sheet.index("<defs>")
        end = sheet.index('<g fill="#182c2d"')
        body = sheet[start:end].replace('<rect width="297" height="210" fill="white"/>', '')
        src.append(f'<svg x="8" y="{y+6}" width="274" height="137" viewBox="11.5 {cy+top} 274 137">{body}</svg>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 405 289" role="img" aria-label="Rear view of speaker and baffle hole patterns">
<rect width="405" height="289" fill="#fff"/>{''.join(src)}
<g font-family="Arial,sans-serif" font-size="6.2" fill="#182c2d"><text x="282" y="69">Rear view · nominal</text>
<text x="282" y="94">Dashed · cabinet opening</text><text x="282" y="112" fill="{TEAL}">Solid · speaker frame</text>
<text x="282" y="130" fill="{RUST}">Dotted · speaker opening</text><text x="282" y="148" fill="{TEAL}">Circles · speaker bolts</text>
<text x="282" y="174">+  294 mm diagonal</text><text x="282" y="192" fill="{RUST}">□  210 mm square side</text>
<text x="282" y="220">No adapter bolt pattern</text><text x="282" y="230">has been confirmed.</text></g></svg>'''


def main():
    data = json.loads((MODULE / "fit-register.json").read_text())
    speaker = data["speaker_adapter_option"]
    cabinet = data["cabinet"]["user_measurements"]
    diagonals = [cabinet[f"C{i}_opposite_hole_centres_mm"] for i in (1,2)]
    sides = [cabinet[f"speaker_{key}_centres_mm"] for key in ("top_adjacent","bottom_adjacent","right_vertical")]
    # The overlay represents the two reported square interpretations only.
    if len(set(diagonals)) != 1 or len(set(sides)) != 1:
        raise ValueError("Cabinet spans differ. Plot individual measured centres before regenerating.")
    aperture = cabinet["S1_aperture"]["diameter_mm"]
    upper, lower = [paper(speaker, half, aperture, diagonals[0], sides[0]) for half in (True,False)]
    diagram = overview(upper,lower)
    (REVIEW / "speaker-adapter-outline.svg").write_text(diagram + "\n")
    template = Template((Path(__file__).with_name("speaker_adapter_reader.html.in")).read_text())
    thickness = speaker["adapter_thickness_mm"]
    projection = [thickness + speaker[key] for key in ("depth_current_mm","depth_earlier_mm")]
    cover = cabinet["upper_cover_installed_AB"]["distance_mm"]
    result = template.substitute(
        upper=upper, lower=lower, frame_gap=f'{(aperture-speaker["frame_diameter_mm"])/2:.1f}',
        p1=f"{projection[0]:.1f}", p2=f"{projection[1]:.1f}", c1=f"{cover-projection[0]:.1f}",
        c2=f"{cover-projection[1]:.1f}", diag=f"{math.sqrt(2)*sides[0]:.2f}",
        web=f'{(speaker["speaker_hole_bcd_mm"]-speaker["cutout_diameter_mm"])/2:.2f}',
        current_source=speaker["source"], earlier_source=speaker["earlier_sheet"], adapter_source=speaker["adapter_source"])
    (REVIEW / "speaker-adapter-fit.html").write_text(result)


if __name__ == "__main__":
    main()
