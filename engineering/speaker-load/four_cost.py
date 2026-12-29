"""Read the China price sheet. Refresh only the marked table with --sync."""

import csv
from decimal import Decimal
from html import escape
from pathlib import Path
import sys

FOLDER = Path(__file__).parent
PRICE_KEYS = ("Low_CNY", "Plan_CNY", "High_CNY")
GROUPS = {"Box": "Catalog and index prices", "Finish": "Assembly and freight allowances",
          "Protection": "Independent protection allowances"}


def render_prices(rows):
    result = []
    totals = [Decimal(0)] * 3
    for group, label in GROUPS.items():
        result.append(f'<tr class="band"><th colspan="5">{label}</th></tr>')
        for row in rows:
            if row["Group"] != group:
                continue
            low, plan, high = (Decimal(row[key]) for key in PRICE_KEYS)
            assert 0 < low <= plan <= high
            assert Decimal(row["Qty"]) * Decimal(row["Unit_CNY"]) == plan
            totals = [x + y for x, y in zip(totals, (low, plan, high))]
            name, source, note, url = (escape(row[key]) for key in ("Part", "Source", "Status", "URL"))
            text = f'<a href="{url}">{source}</a>'
            prices = ''.join(f'<td>{value:,.2f}</td>' for value in (low, plan, high))
            result.append(f'<tr><td><b>{row["Qty"]} × {name}</b><br>{text}</td>{prices}<td>{note}</td></tr>')
        subtotal = ''.join(f'<td>{n:,.2f}</td>' for n in totals)
        caption = {"Box": "Listed items", "Finish": "Box with delivery", "Protection": "All hardware"}[group]
        result.append(f'<tr class="sum"><td>{caption}</td>{subtotal}<td>Running total in CNY</td></tr>')
        print(caption, *totals)
    assert all(row["Group"] in GROUPS for row in rows)
    return "\n".join(result)


def main():
    with (FOLDER / "four-part.csv").open(encoding="utf-8", newline="") as source:
        prices = render_prices(list(csv.DictReader(source)))
    page = FOLDER / "four-part.html"
    start, end = "<!-- prices -->", "<!-- /prices -->"
    original = page.read_text()
    left, middle = original.split(start)
    _, right = middle.split(end)
    revised = left + start + "\n" + prices + "\n" + end + right
    if sys.argv[1:] == ["--sync"]:
        page.write_text(revised)
    elif original != revised:
        raise SystemExit("Review price changes. Run four_cost.py --sync and update narrative totals.")


if __name__ == "__main__":
    main()
