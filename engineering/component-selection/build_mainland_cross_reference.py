"""Join dated mainland catalog observations to the selected one-amplifier BOM."""
import csv
from datetime import datetime
from html import escape
import io
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
FIELDS = (
    "mpn", "manufacturer", "package_as_listed", "fitted_quantity", "references",
    "mainland_c_code", "mainland_item_url", "retail_stock_status", "guangdong_pcs",
    "jiangsu_pcs", "catalog_cny_no_tier", "page_generated_utc", "original_bom_source",
    "matched_current_quantity", "matched_current_references", "base_references_changed_or_on_hold",
)


def join_bom(bom, listings):
    by_mpn = {entry["mpn"]: entry for entry in listings}
    if len(by_mpn) != len(listings):
        raise ValueError("Repeated manufacturer number in the source observations.")
    rows = []
    references = set()
    for line in bom:
        quantity = int(line["quantity_fitted"])
        refs = line["references"].split(";")
        if quantity != len(refs) or len(refs) != len(set(refs)) or references.intersection(refs):
            raise ValueError(f"Incorrect fitted quantity or repeated reference: {line['mpn']}")
        references.update(refs)
        part = by_mpn.get(line["mpn"])
        row = dict.fromkeys(FIELDS, "")
        row.update(mpn=line["mpn"], fitted_quantity=quantity, references=line["references"],
                   original_bom_source=line["supplier_url"], retail_stock_status="not checked")
        if part:
            original_codes = re.findall(r"\bC\d+\b", line["supplier_sku"])
            if original_codes and part["code"] not in original_codes:
                raise ValueError(f"New and saved distributor codes differ for {line['mpn']}")
            if not re.fullmatch(r"C\d+", part["code"]) or not re.fullmatch(
                    r"https://item\.szlcsc\.com/\d+\.html", part["url"]):
                raise ValueError(f"Invalid mainland supplier identity for {line['mpn']}")
            gd, js = part["guangdong_pcs"], part["jiangsu_pcs"]
            if not all(isinstance(n, int) and n >= 0 for n in (gd, js)):
                raise ValueError("Missing retail stock count")
            row.update(manufacturer=part["maker"], package_as_listed=part["package"],
                       mainland_c_code=part["code"], mainland_item_url=part["url"],
                       guangdong_pcs=gd, jiangsu_pcs=js,
                       retail_stock_status="enough shown" if gd + js >= quantity else "short",
                       page_generated_utc=part["page_generated_utc"],
                       catalog_cny_no_tier=part["catalog_cny_tier_unspecified"] or "")
        rows.append(row)
    return rows


def as_csv(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def table(rows):
    head = "<thead><tr>" + "".join(f"<th scope='col'>{t}</th>" for t in
            ["Manufacturer part", "Current positions using this base part", "Package", "Guangdong / Jiangsu",
             "Catalog yuan", "Mainland listing"]) + "</tr></thead>"
    body = []
    for row in sorted(rows, key=lambda item: item["mpn"]):
        url = escape(row["mainland_item_url"], quote=True)
        sku = escape(row["mainland_c_code"])
        stock = (f"{row['guangdong_pcs']:,} / {row['jiangsu_pcs']:,}" if url else "Unverified")
        cells = [f"<b>{escape(row['mpn'])}</b><small>{escape(row['manufacturer'])}</small>",
                 f"{row['matched_current_quantity']}<small>{escape(row['matched_current_references'].replace(';', ', '))}</small>"
                 + (f"<small>Changed or held: {escape(row['base_references_changed_or_on_hold'])}</small>"
                    if row["base_references_changed_or_on_hold"] else ""),
                 escape(row["package_as_listed"]), stock, escape(row["catalog_cny_no_tier"]) or "—",
                 f'<a href="{url}">{sku}</a>' if url else "—"]
        body.append("<tr>" + "".join(f"<td>{s}</td>" for s in cells) + "</tr>")
    return "<table>" + head + "<tbody>" + "".join(body) + "</tbody></table>"


def fallback_section(short, evidence):
    fitted = {r["mpn"]: r for r in short}
    items = []
    for part in evidence["offers"]:
        row = fitted.get(part["mpn"])
        if row is None:
            continue
        scoped_url = escape(part["stock_source_url"], quote=True)
        text = (f'{part["shown_pcs"]:,} shown on the {escape(part["storefront"])} listing. '
                f'The first price tier was {part["first_tier_pcs"]} piece.')
        cells = [f'<b>{escape(part["mpn"])}</b><small>{escape(row["references"].replace(";", ", "))}</small>',
                 str(row["fitted_quantity"]), escape(part["sku"]),
                 f'{text} <a href="{scoped_url}">Stock and pack size</a>']
        items.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    if not items:
        return ""
    return f'''<section id="fallbacks"><h2>Where to get the parts LCSC cannot fill</h2>
<p>{escape(evidence["local_result"])} The table gives DigiKey’s cut-tape order numbers. Enter each number and its needed quantity in the China parts cart. <a href="{escape(evidence["cart_url"], quote=True)}">DigiKey China cart</a>.</p>
<table><thead><tr><th scope="col">Selected part</th><th scope="col">Needed</th><th scope="col">DigiKey order number</th><th scope="col">Supplier evidence</th></tr></thead><tbody>{"".join(items)}</tbody></table>
<p>{escape(evidence["stock_note"])} {escape(evidence["delivery_note"])} <a href="{escape(evidence["delivery_url"], quote=True)}">DigiKey China delivery terms</a>.</p>
<p>{escape(evidence["domestic_note"])} <a href="{escape(evidence["domestic_url"], quote=True)}">Oneyac listing</a>.</p></section>'''


def packing_alternatives(short, review):
    fitted = {r["mpn"]: r for r in short}
    paragraphs = []
    for alt in review["available"]:
        row = fitted.get(alt["selected_mpn"])
        if row is None:
            continue
        paragraphs.append(f'''<p><strong>{escape(row["references"])}.</strong> The selected order number is {escape(row["mpn"])}. The alternate is {escape(alt["alternate_mpn"])} ({escape(alt["code"])}). {escape(alt["match"])} <a href="{escape(alt["manufacturer_url"], quote=True)}">Manufacturer’s ordering codes and pack sizes</a>.</p>
<p>The mainland store listed {alt["partner_available_pcs"]:,} pieces from {escape(alt["provider"])}, with a minimum purchase of {alt["minimum_pcs"]} for the {row["fitted_quantity"]} fitted. Guangdong and Jiangsu warehouse quantities were not reported for this offer. The purchase price and delivery date remain open. <a href="{escape(alt["url"], quote=True)}">Mainland partner offer</a>.</p>''')
    if not paragraphs:
        return ""
    return '<section id="packing-alternatives"><h2>Alternate factory packing for the same part</h2>' + "".join(paragraphs) + f'<p>{escape(review["other_results"])}</p></section>'


def as_html(rows, dataset, physical_positions):
    date = dataset["observed_date"]
    short = [r for r in rows if r["retail_stock_status"] == "short"]
    ready = [r for r in rows if r["retail_stock_status"] == "enough shown"]
    unknown = [r for r in rows if r["retail_stock_status"] == "not checked"]
    matched = sorted(r["page_generated_utc"] for r in rows if r["mainland_item_url"])
    def stamp(value):
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d %b %Y %H:%M UTC")

    times = f"{stamp(matched[0])} to {stamp(matched[-1])}" if matched else "No timestamps recorded"
    total = sum(r["fitted_quantity"] for r in rows)
    ready_count = sum(r["fitted_quantity"] for r in ready)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Selected amplifier parts at mainland LCSC</title>
<link rel="stylesheet" href="../../../docs/engineering-reader/assets/reader.css"><link rel="stylesheet" href="../../../docs/engineering-reader/assets/katex/katex.min.css">
<script defer src="../../../docs/engineering-reader/assets/katex/katex.min.js"></script><script defer src="../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script><script defer src="../../../docs/engineering-reader/assets/math.js"></script>
<style>main{{max-width:1180px}}table{{width:100%;table-layout:fixed;font-size:.91rem}}th,td{{overflow-wrap:anywhere;vertical-align:top}}th:first-child{{width:23%}}td small{{display:block;color:#49615f}}@media(max-width:640px){{table{{display:block;overflow-x:auto;table-layout:auto}}th,td{{min-width:95px}}th:first-child{{min-width:155px}}}}</style>
</head><body><header><nav><a href="../../../docs/engineering-reader/index.html">Engineering reader</a> · <a href="../selected-engineering-bom.csv">Selected build BOM</a></nav></header><main>
<h1>Selected amplifier parts at mainland LCSC</h1>
<p><strong>Before ordering for the current three-board design, use the corrected purchase list.</strong> The spring send, regulator, heater and relay circuits changed after the original selections. The current purchase list identifies parts on hold. <a href="../current-build/current-parts.html">Current build decisions</a> · <a href="../current-build/current-purchase.csv">Download current quantities and part numbers</a>.</p>
<p>The original 600R-1 register covers {physical_positions} positions. It selected {len(rows)} distinct parts for {total} positions. On the date below its own stock check found enough for {len(ready)} lines covering {ready_count} positions. This page preserves that sourcing evidence. The table identifies positions that still use each original part. <a href="../coverage.json">Base circuit register</a>.</p>
<p>The Guangdong and Jiangsu columns count pieces in the retail warehouses. The store can sell small parts in larger multiples. The yuan amount is a catalog indication with no verified quantity tier. Confirm the pack size, price for the purchase quantity and delivery in the parts cart. Assembly stock is a separate check. <a href="https://www.szlcsc.com/">Mainland storefront</a>.</p>
<p>Catalog check date {escape(date)}. The supplier pages carry timestamps from {times}. <a href="selected-mainland-bom.csv" download>Download the {len(rows)}-line base-revision cross-reference</a> · <a href="selected-mainland-listings.json">Dated supplier observations</a>.</p>
<h2>Parts below the fitted quantity</h2>{table(short)}
{packing_alternatives(short, dataset["packing_review"])}
{fallback_section(short, dataset["fallbacks"])}
<h2>Parts with enough pieces shown</h2>{table(ready)}
{("<h2>Parts awaiting a mainland listing</h2>" + table(unknown)) if unknown else ""}
<h2>Vocabulary key</h2><p><strong>Manufacturer part number</strong> identifies the exact item the design calls for. <strong>C-code</strong> identifies its LCSC catalog entry. <strong>Package</strong> is the body and mounting style listed by the supplier. The package labels are preserved in the store’s language. 插件 means through-hole and P is the pin spacing.</p>
</main></body></html>''' + "\n"


def main():
    dataset = json.loads((EVIDENCE / "selected-mainland-listings.json").read_text())
    with (HERE / "selected-engineering-bom.csv").open(newline="") as source:
        rows = join_bom(csv.DictReader(source), dataset["rows"])
    coverage = json.loads((HERE / "coverage.json").read_text())
    selected = {ref: group["selected_mpn"] for group in coverage if group.get("selected_mpn")
                for ref in group["refs"]}
    listed = {ref: row["mpn"] for row in rows for ref in row["references"].split(";")}
    if listed != selected:
        raise ValueError("Selected parts in the sourcing table differ from the circuit parts register.")
    with (HERE / "current-build/current-parts.csv").open(newline="") as source:
        current = {r["reference"]: r for r in csv.DictReader(source) if r["base_selected_part"]}
    if selected != {ref: r["base_selected_part"] for ref, r in current.items()}:
        raise ValueError("Refresh current-build/current-parts.csv from the native drawings.")
    for row in rows:
        refs = row["references"].split(";")
        matched = [ref for ref in refs if current[ref]["current_part"] == row["mpn"]]
        row["matched_current_references"] = ";".join(matched)
        row["matched_current_quantity"] = len(matched)
        row["base_references_changed_or_on_hold"] = ";".join(ref for ref in refs if ref not in matched)
    physical_positions = sum(len(group["refs"]) for group in coverage)
    (EVIDENCE / "selected-mainland-bom.csv").write_text(as_csv(rows))
    (EVIDENCE / "selected-mainland-bom.html").write_text(as_html(rows, dataset, physical_positions))


if __name__ == "__main__":
    main()
