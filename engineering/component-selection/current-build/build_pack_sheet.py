"""Show the retail pack sizes and quantities for the current one-amp purchasing list."""
import csv
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from purchase_decisions import stock_input_digest

HERE = Path(__file__).resolve().parent


def render(purchase_path, receipt):
    with purchase_path.open(newline="") as source:
        selections = list(csv.DictReader(source))
    if (sha256(purchase_path.read_bytes()).hexdigest() != receipt["input_sha256"]
            and stock_input_digest(selections) != receipt.get("stocked_input_sha256")):
        raise ValueError("Refresh the pack receipt for the revised stocked order lines")
    selected = [part for part in selections if part["current_part"]]
    with_mainland_code = sum(bool(part["mainland_code"]) for part in selected)
    fitted_total = sum(int(part["circuit_quantity"]) for part in selected)
    stocked = {r["mainland_code"]: r for r in selections if r["retail_status"] == "Enough shown"}
    observations = receipt["rows"]
    if len(observations) != len(stocked) or {r["code"] for r in observations} != stocked.keys():
        raise ValueError("Pack receipt and purchase list cover different stock codes")
    body = []
    for row in observations:
        part = stocked[row["code"]]
        if row["mpn"] != part["current_part"] or row["fit_pcs"] != int(part["circuit_quantity"]):
            raise ValueError(f'Check identity and fitted quantity for {row["code"]}')
        cells = [escape(row["mpn"]), escape(part["references"].replace(";", ", ")), str(row["fit_pcs"])]
        if "purchase_pcs" in row:
            cells += [str(row[key]) for key in ("minimum_pcs", "increment_pcs", "purchase_pcs", "excess_pcs")]
            cells.append("Enough" if row["enough_for_purchase"] else "Short")
        else:
            cells += ["—"] * 4 + ["Check source"]
        cells.append(f'<a href="{escape(row["source_url"], quote=True)}">{escape(row["code"])}</a>')
        body.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    missing = []
    held = []
    for part in selections:
        if part["retail_status"] == "Enough shown":
            continue
        if part["retail_status"] in ("Hold", "Do not fit"):
            held.append(f'<li><strong>{escape(part["references"])}</strong> {escape(part["review"].removeprefix("Hold: "))}</li>')
            continue
        links = []
        if part["supplier_route"]:
            links.append(f'<a href="{escape(part["supplier_route"], quote=True)}">Supplier listing</a>')
        if part["alternative_packing_url"]:
            links.append(f'<a href="{escape(part["alternative_packing_url"], quote=True)}">Mainland partner packing</a>')
        positions = escape(part["references"].replace(";", ", "))
        missing.append(f'<tr><td>{escape(part["current_part"])}</td><td>{positions}</td>'
                       f'<td>{part["circuit_quantity"]}</td><td>{escape(part["review"])} {" · ".join(links)}</td></tr>')
    hold_section = ('<h2>Positions withheld or omitted</h2><ul>' + "".join(held) + '</ul>') if held else ""
    t = receipt["summary"]
    rows = "".join(body)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Loose parts for one Renegade amplifier</title><link rel="stylesheet" href="../../../docs/engineering-reader/assets/reader.css">
<link rel="stylesheet" href="../../../docs/engineering-reader/assets/katex/katex.min.css"><script defer src="../../../docs/engineering-reader/assets/katex/katex.min.js"></script><script defer src="../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script><script defer src="../../../docs/engineering-reader/assets/math.js"></script>
<style>main{{max-width:78rem}} .pack-table{{overflow-x:auto}} table{{width:100%}} td,th{{vertical-align:top}} th{{white-space:nowrap}}</style></head><body>
<header><nav><a href="current-parts.html#mainland-order">Current purchase list</a> · <a href="../../../docs/engineering-reader/index.html">Engineering reader</a></nav></header><main>
<h1>Original board pack sizes</h1><p><strong>Hold the board order.</strong> Use these counts for comparison only. See the <a href="../../whole-amp/revision-b/parts.html">revision B decisions</a>.</p>
<p>The boards and EL34 sockets use {fitted_total} selected pieces across {len(selected)} distinct part numbers. Mainland LCSC has an exact catalog code for {with_mainland_code} of the {len(selected)} and enough loose stock for {t['warehouse_sufficient_lines']} of the {len(selected)}.</p>
<p>On {escape(receipt['checked_utc'][:10])}, the smallest packs for those {t['verified_pack_lines']} stocked part numbers supplied {t['purchase_pcs_on_verified_lines']:,} pieces. One amp uses {t['fit_pcs_on_verified_lines']} of them, leaving {t['excess_pcs_on_verified_lines']:,} spares.</p>
<p>The import file uses the quantity fitted per amp. The store converts that demand into a purchase quantity. Prices at the required quantity were verified for {t['verified_price_lines']} lines. The order total, freight and delivery date remain open. <a href="current-purchase.csv">All selected positions and backup sources</a>.</p>
<div class="pack-table"><table><thead><tr><th>Manufacturer part</th><th>Position</th><th>Fit</th><th>Minimum</th><th>Buy in steps of</th><th>Buy</th><th>Spare</th><th>Loose stock</th><th>Retail listing</th></tr></thead><tbody>{rows}</tbody></table></div>
<section id="shortages"><h2>Parts still needed from another source</h2><p>These current selections are outside the mainland import. Check the supplier’s quantity, delivery to the build address and minimum order before committing funds. The reverb diodes also have a <a href="current-parts.html#clamp-trial">mainland sample awaiting electrical and fit checks</a>.</p>
<div class="pack-table"><table><thead><tr><th>Manufacturer part</th><th>Positions</th><th>Fit</th><th>Source and conditions</th></tr></thead><tbody>{"".join(missing)}</tbody></table></div></section>
{hold_section}
<p>The minimum is the smallest loose order. The step is the number of pieces in each additional sale unit. The stock check uses the two mainland warehouses. The counts exclude parts set aside for board assembly. <a href="retail-packs.json">Dated warehouse and package records</a> · <a href="https://www.szlcsc.com/help/1108.html">LCSC order quantities</a>.</p></main></body></html>
'''


if __name__ == "__main__":
    receipt = json.loads((HERE / "retail-packs.json").read_text())
    (HERE / "retail-packs.html").write_text(render(HERE / "current-purchase.csv", receipt))
