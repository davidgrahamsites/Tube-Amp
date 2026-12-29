"""Publish source-linked figures beside each journal issue without rewriting its record."""

import os
import re
from hashlib import sha256
from html import escape
from urllib.parse import quote
from pathlib import Path
from bs4 import BeautifulSoup
from journal_plot_specs import add_plot
from figure_sources import JOURNAL, ROOT, FIGURES, SHEETS, EXISTING, SPECIAL, FEEDBACK, figure_path

TOOLS = Path(__file__).resolve().parent
HEADING = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1>", re.I | re.S)
IDENTIFIER = re.compile(r"\b(CB|FB|VAL|CU|VS|FIT|HD)[-‑–](\d+)")
MANAGED = re.compile(r"<!-- journal-art begin -->.*?<!-- journal-art end -->\n?", re.S)
LEGACY = {
    "01-packages-and-rating-coverage",
    "02-contacts-and-rectifier-integration",
    "03-heater-divider-fault-boundary",
    "heater-interface-boundary",
}
OTHER_ISSUES = {
    ("CU", 2): (
        "reverb-header",
        "The reverb amplifier draws current through both supply rails. Trace width and copper thickness determine how much voltage is lost and how much heat those paths generate under load.",
    ),
    ("FB", 173): (
        "reverb-header",
        "A board drawing gives the trace width, but the fabricator determines its minimum copper thickness. The reverb supply path and plated vias need enough copper to carry their current at that minimum.",
    ),
    ("VS", 2): (
        "reverb-header",
        "The ground trace beside C607 passes close to another capacitor pad. The chosen spacing must suit the voltage that can appear between the pads, including when a connection fails.",
    ),
    ("FIT", 12): (
        "tray",
        "Even with the board removed from the combo, tall parts can block a screwdriver from reaching a mounting screw. The builder needs a clear approach to each hole on the bench.",
    ),
}
FOLLOWUPS = {
    "Steered-bias follow-up": (
        "contacts",
        "The mute transistors stay connected to the return while the guitarist plays. Steering their bias with a diode might reduce distortion, but changing that bias when mute is requested can send a voltage pulse onward to the mixer.",
    ),
    "Loaded-tube follow-up": (
        "drive-tone",
        "A control tied to a coupling capacitor can acquire voltage from the tube stage that drives it. The level across the pot during a fault depends on how the connected tube and supply respond.",
    ),
    "26 November 2026 — exact pot-rating source review": (
        "drive-tone",
        "The controls have to withstand both voltage and track heating. A family rating or a brief insulation test alone cannot establish the operating limit for the exact pot the builder would buy.",
    ),
}


def heading_title(html):
    return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)


def issue_heading(title):
    return bool(IDENTIFIER.search(title) or title in FOLLOWUPS)



PAGE_CHECKPOINTS = {"output-bias-feed": 435}
MANUAL = {
    509,
    508,
    423, 503, 507, 504, 505, 506, 427, 478, 496, 497, 500, 480, 481, 482, 483, 485, 428, 429, 430, 431, 432, 433, 434, 435, 436, 437, 438, 439, 440, 441, 442, 443, 444, 445, 447, 448, 449, 450, 453, 454, 455, 456, 457, 458, 459, 460, 461, 462, 463, 464, 465, 466, 467, 468, 469, 470, 486, 487, 488, 489, 490, 491}


def load_context():
    pages = {}
    checks = {}
    for file, target in (
        ("page-context.txt", pages),
        ("checkpoint-context.txt", checks),
    ):
        for row in (TOOLS / file).read_text().splitlines():
            if not row.strip() or row.startswith("#"):
                continue
            ids, key, description = row.split("|", 2)
            if target is pages:
                pages[ids] = (key, description)
                continue
            for item in ids.split(","):
                values = list(map(int, item.split("-")))
                for n in range(values[0], values[-1] + 1):
                    if n in checks:
                        raise ValueError(f"Duplicate checkpoint {n}")
                    checks[n] = (key, description)
    for row in (TOOLS / "checkpoint-overrides.txt").read_text().splitlines():
        number, description = row.split("|", 1)
        n = int(number)
        checks[n] = (checks[n][0], description)
    return pages, checks


def url(page, source, fragment=""):
    return quote(os.path.relpath(source, page.parent), safe="/") + (
        "#" + quote(fragment, safe="=-_") if fragment else ""
    )


def figure(page, image, caption, source, fragment="", label="Open source"):
    if not source.is_file() or not image.is_file():
        raise FileNotFoundError((source, image))
    src = escape(url(page, image), quote=True)
    return (
        f'<figure class="journal-visual"><a href="{src}" aria-label="Enlarge figure">'
        f'<img loading="lazy" decoding="async" src="{src}" alt="{escape(caption.split(". ")[0], quote=True)}"></a>'
        f'<figcaption>{escape(caption)} <a href="{escape(url(page, source, fragment), quote=True)}">{label}</a>.</figcaption></figure>'
    )


def circuit(page, key, number):
    if number in SPECIAL:
        name, caption, source = SPECIAL[number]
        if number == 500:
            return figure(
                page,
                ROOT / "engineering/component-selection/current-build/powered-winding-load.svg",
                caption,
                ROOT / source,
                label="Powered-load source record",
            )
        if number == 470:
            return figure(
                page,
                ROOT / "engineering/whole-amp/simulation/normalled-return-completion.svg",
                caption,
                ROOT / source,
                label="CB-470 full-circuit receipt",
            )
        if number == 469:
            return figure(
                page,
                ROOT / "engineering/whole-amp/simulation/return-winding-power-bounds.svg",
                caption,
                ROOT / source,
                label="CB-469 model receipt",
            )
        if number == 468:
            image = ROOT / "engineering/component-selection/current-build/r220k-reservoir.svg"
            if page.stem == "current-power-packaging":
                image = ROOT / "engineering/component-selection/current-build/r220k-heater.svg"
                caption = "Frozen old heater-reference sheet. R506 fed HREF from B_SCREEN; C505 shorted puts the assumed source voltage across that resistor."
            return figure(page, image, caption, ROOT / source, label="Circuit and purchase evidence")
        if number == 467:
            return figure(
                page,
                ROOT / "engineering/whole-amp/simulation/return-winding-offset.svg",
                caption,
                ROOT / source,
                label="CB-467 model receipt",
            )
        if number == 466:
            return figure(
                page,
                ROOT / "engineering/component-selection/picofarad-caps/cb466-leads.svg",
                caption,
                ROOT / source,
                label="Fit receipt",
            )
        if number == 465:
            return figure(
                page,
                FIGURES / (name + ".svg"),
                caption,
                ROOT / source,
                label="C214 supply route",
            )
        if number == 464:
            return figure(
                page,
                FIGURES / (name + ".svg"),
                caption,
                ROOT / source,
                label="R601 evidence",
            )
        if number == 463:
            return figure(
                page,
                FIGURES / (name + ".svg"),
                caption,
                ROOT / source,
                label="Voltage receipt",
            )
        if number == 462:
            return figure(
                page,
                ROOT / "engineering/whole-amp/simulation/return-winding-grounded-shunt.svg",
                caption,
                ROOT / source,
                label="Model receipt",
            )
        if number == 441:
            return figure(
                page,
                FIGURES / (name + ".svg"),
                caption,
                ROOT / source,
                label="Drawing source",
            )
        return figure(
            page,
            FIGURES / (name + ".svg"),
            caption,
            ROOT / source,
            label="Model record",
        )
    if key in SHEETS:
        source, n, caption = SHEETS[key]
        drawing = ROOT / source
        if key == "return-cell" and number is not None and number < 6:
            caption = "This later PA340 drawing locates the effects-return interface. The early trial described here used a discrete output stage."
        reader = drawing.with_suffix(".html")
        if reader.exists():
            return figure(
                page,
                figure_path(key),
                caption,
                reader,
                "sheet-" + str(n),
                "Full schematic, sheet " + str(n),
            )
        return figure(
            page,
            figure_path(key),
            caption,
            drawing,
            "page=" + str(n),
            "Full schematic, sheet " + str(n),
        )
    source, caption = EXISTING[key]
    if key == "return-jack":
        return figure(
            page,
            figure_path(key),
            caption,
            (ROOT / SHEETS["jack-sheet"][0]).with_suffix(".html"),
            "sheet-1",
            "Full schematic, sheet 1",
        )
    return figure(page, figure_path(key), caption, ROOT / source, label="Source figure")


def block(contents):
    return "<!-- journal-art begin -->" + contents + "<!-- journal-art end -->\n"


def table_anchor(table):
    text = " ".join(table.stripped_strings)
    return "journal-table-" + sha256(text.encode()).hexdigest()[:12]


TABLE = re.compile(r"<table\b[^>]*>.*?</table>", re.I | re.S)


def mark_table(match):
    plain = match[0]
    table = BeautifulSoup(plain, "html.parser").table
    if table.has_attr("id"):
        return plain
    return re.sub(
        r"<table\b",
        lambda _: '<table id="' + table_anchor(table) + '"',
        plain,
        count=1,
        flags=re.I,
    )



def publish(page, pages, checks):
    if page.stem in LEGACY:
        return
    raw = TABLE.sub(mark_table, MANAGED.sub("", page.read_text()))
    heads = [
        h
        for h in HEADING.finditer(raw)
        if int(h[1]) <= 2 or issue_heading(heading_title(h[2]))
    ]
    edits = []
    for index, h in enumerate(heads):
        level = int(h[1])
        title = BeautifulSoup(h[2], "html.parser").get_text(" ", strip=True)
        identity = IDENTIFIER.search(title) if level != 1 else None
        if level != 1 and not issue_heading(title):
            continue
        number = int(identity[2]) if identity else None
        if level == 1:
            number = PAGE_CHECKPOINTS.get(page.stem)
        if title in FOLLOWUPS:
            key, intro = FOLLOWUPS[title]
        elif identity and (identity[1], number) in OTHER_ISSUES:
            key, intro = OTHER_ISSUES[identity[1], number]
        elif identity and identity[1] == "FB":
            key, intro = FEEDBACK[number]
        elif number is not None:
            key, intro = checks[number]
        else:
            key, intro = pages[page.stem]
        end = heads[index + 1].start() if index + 1 < len(heads) else len(raw)
        # An article introduction can span ordinary subheadings. Stop at its
        # next distinct investigation so plots always come from the right issue.
        scope_end = end
        if level == 1:
            for following in heads[index + 1 :]:
                if issue_heading(heading_title(following[2])):
                    scope_end = following.start()
                    break
            else:
                scope_end = len(raw)
        scope = BeautifulSoup(raw[h.end() : scope_end], "html.parser")
        if number == 427 and scope.select_one(
            'figure[data-source="return-live-jack.json"]'
        ):
            continue
        first = re.match(r"\s*(<p\b[^>]*>.*?</p>)", raw[h.end() : end], re.S | re.I)
        already = bool(
            first
            and (
                "journal-problem" in first[1]
                or "journal-context" in first[1]
                or number in MANUAL
            )
        )
        pos = h.end() + first.end() if already else h.end()
        body = "" if already else f'<p class="journal-problem">{escape(intro)}</p>'
        anchor_match = re.search(
            r'<section\b[^>]*\bid=["\']([^"\']+)["\'][^>]*>\s*$',
            raw[max(0, h.start() - 220) : h.start()],
            re.I,
        )
        anchor = anchor_match[1] if anchor_match else ""
        if level != 1 and not anchor and not re.search(r"\bid=", h[0].split(">", 1)[0]):
            unique = (
                f"journal-{identity[1].lower()}-{number:03d}-{index}"
                if identity
                else f"journal-followup-{index}"
            )
            edits.append((h.start() + 3, f' id="{unique}"'))
        # New CB458–461 entries already carry their canonical sourced visual
        # (including a real catalog-count table for CB461); do not add a second
        # generic board or schematic image beside it.
        skip_visual = (
            number in {458, 459, 461, 504, 505, 506, 507, 508, 509, 478, 480, 481, 482, 483, 485, 487, 488, 489, 503}
            or (page.stem == "composite-return-feasibility" and number in {496, 497, 500})
            or (page.stem == "pa-feed-negative-budget" and number in {496, 497})
        )
        visual = "" if skip_visual else circuit(page, key, number)
        body += visual + add_plot(scope, page, number, figure, table_anchor)
        if body:
            edits.append((pos, block(body)))
    for pos, addition in sorted(edits, reverse=True):
        raw = raw[:pos] + addition + raw[pos:]
    css = '<link rel="stylesheet" href="../figures/journal-art.css">'
    if css not in raw:
        raw = raw.replace("</head>", css + "</head>", 1)
    if raw != page.read_text():
        page.write_text(raw)


if __name__ == "__main__":
    pages, checks = load_context()
    entries = sorted(JOURNAL.glob("*/*.html"))
    for page in entries:
        publish(page, pages, checks)
    used = set()
    for page in entries:
        used.update(re.findall(r"/comparisons/([0-9a-f]{14}\.svg)", page.read_text()))
    # Only the generated, content-addressed plots belong to this factory.
    if not used:
        raise ValueError("No published comparison references found")
    for plot in (FIGURES / "comparisons").glob("*.svg"):
        if re.fullmatch(r"[0-9a-f]{14}\.svg", plot.name) and plot.name not in used:
            plot.unlink()
