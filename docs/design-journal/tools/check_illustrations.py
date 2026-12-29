"""Audit issue-level journal coverage, local links, and drawing backgrounds."""

import json
import subprocess
import tempfile
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from PIL import Image
from figure_sources import JOURNAL, FIGURES, ROOT, SHEETS
from illustrate_entries import issue_heading, LEGACY
from journal_cad_art import PCB


@lru_cache(maxsize=200)
def anchors(path):
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    return {tag["id"] for tag in soup.select("[id]")}


def check_link(page, ref, errors):
    u = urlsplit(ref)
    if u.scheme or u.netloc:
        return
    target = (page.parent / unquote(u.path)).resolve() if u.path else page
    if not target.exists():
        errors.add(f"{page.relative_to(ROOT)} -> {ref}")
    elif (
        target.suffix == ".html"
        and u.fragment
        and unquote(u.fragment) not in anchors(target)
    ):
        errors.add(f"{page.relative_to(ROOT)} -> {ref}")


def inspect_page(page, errors):
    soup = BeautifulSoup(page.read_text(), "html.parser")
    for tag in soup.select("[href],img[src]"):
        check_link(page, tag.get("href") or tag["src"], errors)
    entries = []
    headed = [soup.h1] + [
        h
        for h in soup.select("h2,h3,h4,h5,h6")
        if issue_heading(h.get_text(" ", strip=True))
    ]
    for h in headed:
        title = " ".join(h.get_text(" ", strip=True).split())
        is_legacy = page.stem in LEGACY
        source_tables = []
        if is_legacy:
            intro = soup.find(id="the-problem")
            first = intro.find_next("p") if intro else None
            images = soup.select("img")
        else:
            first = h.find_next_sibling("p")
            # Only adjacent figures before the next technical heading count.
            images = []
            for item in h.find_all_next(["h1", "h2", "h3", "h4", "h5", "h6", "figure"]):
                if item.name != "figure":
                    if item.name in ("h1", "h2") or issue_heading(
                        item.get_text(" ", strip=True)
                    ):
                        break
                    continue
                images.extend(item.select("img"))
            if h.name == "h1" and h.find_next_sibling("p") is None:
                first = None
            section = h.find_parent("section")
            source_tables = [
                fig for fig in (section.select('figure[data-journal-table="true"]') if section else [])
                if fig.select_one("table") and fig.select_one("figcaption a[href]")
            ]
        if not first or len(first.get_text(" ", strip=True)) < 50 or (not images and not source_tables):
            errors.add(f"Missing issue/figure at {page.name}: {title[:80]}")
        for img in images:
            if not img.get("alt", "").strip():
                errors.add(f"Missing alt at {page.name}: {title}")
            if not is_legacy:
                fig = img.find_parent("figure")
                if not fig or not fig.select_one("figcaption a[href]"):
                    errors.add(f"Missing figure source at {page.name}: {title}")
        section = h.find_parent("section")
        entries.append(
            {
                "title": title,
                "anchor": h.get("id") or (section and section.get("id")) or "",
                "figures": [img["src"] for img in images] or [
                    fig.select_one("figcaption a[href]")["href"] for fig in source_tables
                ],
            }
        )
    return entries


def check_cad(errors):
    cad = [FIGURES / (k + ".png") for k in SHEETS] + [FIGURES / "j4-return-contact.png"]
    vectors = [FIGURES / (k + ".svg") for k in PCB] + [
        FIGURES / "ready-echo.svg",
        FIGURES / "ready-coupling.svg",
        FIGURES / "analog-gate-monitor.svg",
        FIGURES / "clock-power.svg",
        FIGURES / "timing-veto.svg",
        FIGURES / "wire-pulldowns.svg",
        FIGURES / "grid-bias-hold.svg",
        FIGURES / "bias-reserve-proof.svg",
        FIGURES / "independent-grid-bias.svg",
        FIGURES / "residual-monitor.svg",
        FIGURES / "return-equalizer-parts.svg",
        FIGURES / "return-winding-load-check.svg",
        FIGURES / "return-winding-forward.svg",
        FIGURES / "effects-return-gain-path.svg",
        FIGURES / "return-mute-bench-interface.svg",
        FIGURES / "interboard-audio-harness.svg",
        FIGURES / "main-bare-solder-lands.svg",
        FIGURES / "aux-bank-harness.svg",
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for src in cad + vectors:
            raster = src
            if src in vectors:
                raster = Path(tmp) / (src.stem + ".png")
                subprocess.run(
                    ["rsvg-convert", "-w", "950", "-o", str(raster), str(src)],
                    check=True,
                )
            with Image.open(raster) as original:
                rgba = original.convert("RGBA")
                bins = Counter(rgba.getdata())
                # At fractional SVG aspect ratios the rasterizer antialiases
                # the outermost half pixel beyond the vector's viewport.
                field = (
                    rgba.crop((1, 1, rgba.width - 1, rgba.height - 1))
                    if src in vectors
                    else rgba
                )
                if (
                    field.getextrema()[3] != (255, 255)
                    or bins[(0, 0, 0, 255)] / rgba.width / rgba.height < 0.12
                ):
                    errors.add("Missing opaque black drawing field: " + src.name)
                bright = sum(
                    n for (r, g, b, a), n in bins.items() if max(r, g, b) >= 145
                )
                if bright < 100:
                    errors.add("Missing visible drawing: " + src.name)
                if src.name == "j4-return-contact.png":
                    # A retained hairline must still connect the tip to PEDAL_RETURN.
                    if not all(
                        any(
                            g > 130 and g > 1.45 * r
                            for r, g, b, a in (
                                rgba.getpixel((x, y)) for y in range(138, 146)
                            )
                        )
                        for x in (285, 350, 420, 460)
                    ):
                        errors.add("J4 tip net lost in rendering")
    return len(cad) + len(vectors)


def main():
    errors = set()
    pages = {
        str(p.relative_to(JOURNAL)): inspect_page(p, errors)
        for p in sorted(JOURNAL.glob("*/*.html"))
    }
    cad = check_cad(errors)
    if errors:
        print("\n".join(sorted(errors)))
        raise SystemExit(1)
    count = sum(map(len, pages.values()))
    output = {
        "scope": "Article openings, numbered technical issues at every heading level, and separately titled follow-up investigations in the HTML journal. Chapters and derivations are separate reading locations.",
        "pages": len(pages),
        "locations": count,
        "black_cad_figures": cad,
        "unique_figures": len(
            {
                (JOURNAL / f).parent.joinpath(src).resolve()
                for f, data in pages.items()
                for item in data
                for src in item["figures"]
            }
        ),
        "entries": pages,
    }
    (FIGURES / "coverage.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"{len(pages)} pages, {count} illustrated reading locations, {output['unique_figures']} distinct figures, {cad} opaque black drawings. All local targets and HTML anchors resolve."
    )


if __name__ == "__main__":
    main()
