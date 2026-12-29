"""Convert comparable scalar columns from a cited test table into a labelled plot."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import re
import textwrap
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from figure_sources import ROOT, FIGURES

UNITS = r"(?:mV|V|µA|μA|mA|A|mW|W|mJ|J|ms|µs|μs|ns|s|kHz|Hz|kΩ|MΩ|Ω|pF|nF|µF|µH|mH|H|mm|°C|%|dB)"
NUMBER = re.compile(
    r"([+−–-]?\d+(?:,\d{3})*(?:\.\d+)?)\s*(" + UNITS + r")?(?:\s+(peak|rms|RMS))?$",
    re.I,
)
USEFUL = re.compile(
    r"peak|residual|output|margin|power|temperature|delay|level|voltage|current|dissipation|headroom|energy|loss|gain|swing|time|stress|maximum|minimum|clearance|reserve|load|response|overshoot|drive|trip|settling",
    re.I,
)
IGNORE = re.compile(
    r"^(?:case|condition|part|reference|part number|step size|model|input condition|setting)$",
    re.I,
)


@lru_cache(maxsize=240)
def document(path):
    return BeautifulSoup(path.read_text(), "html.parser")


def table_candidates(entry, page):
    for table in entry.find_all("table"):
        yield table, page, ""
    for link in entry.select("a[href]"):
        u = urlsplit(link["href"])
        if u.scheme or u.netloc or not u.fragment or not u.path.endswith(".html"):
            continue
        source = (page.parent / unquote(u.path)).resolve()
        if not source.exists() or "design-journal" in source.parts:
            continue
        section = document(source).find(id=unquote(u.fragment))
        if section is None:
            continue
        if section.name in ("h2", "h3", "h4"):
            for node in section.find_next_siblings():
                if node.name in ("h2", "h3", "h4"):
                    break
                if node.name == "table":
                    yield node, source, u.fragment
                else:
                    for table in node.select("table"):
                        yield table, source, u.fragment
        else:
            for table in section.select("table"):
                yield table, source, u.fragment


def clean(cell):
    return " ".join(cell.get_text(" ", strip=True).replace("\xa0", " ").split())


@dataclass(frozen=True)
class Series:
    quantity: str
    unit: str
    labels: tuple
    values: tuple
    category: str
    source: Path
    anchor: str


def scalar_column(table, source, anchor):
    rows = []
    for tr in table.find_all("tr", recursive=True):
        if tr.find_parent("table") is not table:
            continue
        cells = tr.find_all(["th", "td"], recursive=False)
        if any(c.has_attr("colspan") or c.has_attr("rowspan") for c in cells):
            return
        rows.append([clean(c) for c in cells])
    if not 3 <= len(rows) <= 19 or not rows[0] or len(set(map(len, rows))) != 1:
        return
    header, *body = rows
    for j in sorted(
        range(1, len(header)), key=lambda k: (not bool(USEFUL.search(header[k])), k)
    ):
        name = header[j]
        if not name or len(name) > 76 or IGNORE.search(name) or not USEFUL.search(name):
            continue
        parsed = [NUMBER.fullmatch(row[j]) for row in body]
        if not all(parsed):
            continue
        units = {m[2] or "" for m in parsed}
        qualifiers = {str(m[3] or "").lower() for m in parsed}
        if len(units) != 1 or len(qualifiers) != 1:
            continue
        unit = units.pop()
        if not unit:
            match = re.search(r"[\[(,·]\s*(" + UNITS + r")\s*[\])]?\s*$", name)
            if not match:
                continue
            unit = match[1]
        values = tuple(
            float(m[1].replace("−", "-").replace("–", "-").replace(",", ""))
            for m in parsed
        )
        if len(set(values)) < 2:
            continue
        if len(body) > 12:
            continue
        # Preserve enough condition columns to identify every plotted row.
        prefix = [0]
        while True:
            labels = tuple(" · ".join(row[k] for k in prefix) for row in body)
            if len(set(labels)) == len(body):
                break
            k = prefix[-1] + 1
            if k >= j:
                break
            prefix.append(k)
        if len(set(labels)) != len(body) or any(not s or len(s) > 100 for s in labels):
            continue
        category = " · ".join(header[k] for k in prefix)
        if not category or len(category) > 90:
            continue
        qualifier = qualifiers.pop()
        if qualifier and qualifier not in name.lower():
            name += " (" + qualifier + ")"
        return Series(name, unit, labels, values, category, source, anchor)


def render(series):
    payload = json.dumps(
        [
            series.quantity,
            series.unit,
            series.category,
            series.labels,
            series.values,
            series.source.relative_to(ROOT).as_posix(),
            series.anchor,
        ],
        ensure_ascii=False,
    )
    key = hashlib.sha256(payload.encode()).hexdigest()[:14]
    outfile = FIGURES / "comparisons" / (key + ".svg")
    outfile.parent.mkdir(exist_ok=True)
    if not outfile.exists():
        wraps = [textwrap.fill(x, 36, break_long_words=False) for x in series.labels]
        height = max(2.5, 1.3 + 0.40 * sum(s.count("\n") + 1 for s in wraps))
        plt.rcParams.update(
            {
                "svg.fonttype": "none",
                "svg.hashsalt": "renegade-journal-table-v1",
                "font.size": 10,
            }
        )
        fig, ax = plt.subplots(figsize=(8.1, height), layout="constrained")
        y = list(range(len(wraps)))
        ax.scatter(series.values, y, s=54, c="#11625f", zorder=3)
        value_span = max(series.values) - min(series.values)
        for i, v in enumerate(series.values):
            ax.annotate(
                f"{v:.6g}",
                (v, i),
                xytext=(8, 0),
                textcoords="offset points",
                va="center",
                fontsize=9,
            )
        ax.set(
            yticks=y,
            yticklabels=wraps,
            ylim=(len(wraps) - 0.46, -0.46),
            xlabel=series.quantity + "  [" + series.unit + "]",
        )
        ax.set_xlim(
            min(series.values) - value_span * 0.12,
            max(series.values) + value_span * 0.32,
        )
        ax.ticklabel_format(axis="x", useOffset=False)
        ax.grid(axis="x", alpha=0.22)
        ax.tick_params(axis="y", length=0, pad=8)
        ax.spines[["top", "right", "left"]].set_visible(False)
        fig.savefig(outfile, metadata={"Date": None})
        plt.close(fig)
    return outfile
