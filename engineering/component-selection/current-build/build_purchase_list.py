"""Group current order identities for the positions reviewed for the working prototype."""
import csv
from collections import defaultdict
import json
import re
from pathlib import Path

from purchase_decisions import reviewed_positions, selected_offers

HERE = Path(__file__).resolve().parent
FIELDS = (
    "current_part", "circuit_quantity", "references", "mainland_code", "mainland_url",
    "guangdong_loose", "jiangsu_loose", "retail_status", "supplier_route", "review",
    "alternative_packing_url",
)


def build(positions, offers, routes, decisions=None):
    by_part = defaultdict(list)
    unresolved = []
    used = set()
    for row in reviewed_positions(positions, decisions or {"exceptions": []}):
        ref = row["reference"]
        if ref in used:
            raise ValueError(f"Repeated selected position {ref}")
        used.add(ref)
        if row["current_part"]:
            by_part[row["current_part"]].append(ref)
        else:
            unresolved.append((ref, row["status"]))
    result = []
    for part, refs in sorted(by_part.items()):
        offer = offers.get(part, {})
        gd = offer.get("guangdong_pcs")
        js = offer.get("jiangsu_pcs")
        status = "Not verified"
        if gd is not None and js is not None:
            status = "Enough shown" if gd + js >= len(refs) else "Short"
        route = routes.get(part, {})
        result.append(dict(current_part=part, circuit_quantity=len(refs), references=";".join(sorted(refs)),
                           mainland_code=offer.get("code", ""), mainland_url=offer.get("url", ""),
                           guangdong_loose=gd, jiangsu_loose=js, retail_status=status,
                           supplier_route=route.get("url", ""), review=route.get("order_note", ""),
                           alternative_packing_url=route.get("alternative_packing_url", "")))
    for ref, reason in sorted(unresolved):
        omitted = reason.startswith("Do not fit:")
        result.append(dict(current_part="", circuit_quantity=0 if omitted else 1, references=ref,
                           retail_status="Do not fit" if omitted else "Hold", review=reason))
    return result


def write_mainland_import(rows):
    """Use fitted quantities for one amp. The store calculates its purchase quantities."""
    ready = [row for row in rows if row["retail_status"] == "Enough shown"]
    codes = set()
    for row in ready:
        code = row["mainland_code"]
        if not re.fullmatch(r"C[0-9]+", code) or code in codes:
            raise ValueError(f"Missing or duplicate mainland product code: {code}")
        codes.add(code)
    with (HERE / "mainland-one-amp.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("序号", "型号", "封装", "参数/规格", "单套用量", "品牌", "分类", "商品编号", "物料编码", "位号"))
        for number, row in enumerate(ready, start=1):
            refs = row["references"].replace(";", ",")
            writer.writerow((number, row["current_part"], "", "", row["circuit_quantity"],
                             "", "", row["mainland_code"], "", refs))


def main():
    listings = HERE.parent / "evidence/selected-mainland-listings.json"
    evidence = json.loads(listings.read_text())
    offers = evidence["rows"]
    routes = {part["mpn"]: {
        "url": part["stock_source_url"],
        "order_note": f'{part["storefront"]} order number {part["sku"]}. Confirm current checkout stock.'
    } for part in evidence["fallbacks"]["offers"]}
    for part in json.loads((HERE / "supply-routes.json").read_text())["parts"]:
        local = part["mainland_lcsc"]
        offers.append({"mpn": part["mpn"], "code": local["sku"], "url": local["catalog_url"],
                       "guangdong_pcs": local["guangdong_loose_pcs"], "jiangsu_pcs": local["jiangsu_loose_pcs"]})
        if "digikey_backorder" in part:
            seller = part["digikey_backorder"]
            routes[part["mpn"]] = {"url": seller["catalog_url"],
                                   "order_note": f'DigiKey {seller["sku"]}, backorder. Ship date unconfirmed.'}
        elif "mouser" in part:
            seller = part["mouser"]
            routes[part["mpn"]] = {"url": seller["indexed_exact_product"],
                                   "order_note": f'Mouser {seller["sku"]}, one-piece tier. China stock unconfirmed.'}
    decisions = json.loads((HERE / "current-decisions.json").read_text())
    for mpn, local in selected_offers(decisions).items():
        offers.append({"mpn": mpn, "code": local["sku"], "url": local["catalog_url"],
                       "guangdong_pcs": local["guangdong_loose_pcs"], "jiangsu_pcs": local["jiangsu_loose_pcs"]})
        refs = [d["reference"] for d in decisions["exceptions"] if d["current_part"] == mpn]
        routes[mpn] = {"url": local["catalog_url"],
                       "order_note": f'Minimum {local["minimum_pcs"]} loose pieces in steps of {local["order_step_pcs"]}. '
                                     f'Prototype selection at {", ".join(refs)}.'}
    for decision in decisions["exceptions"]:
        if "backup" in decision:
            routes[decision["current_part"]] = decision["backup"]
    for alternative in evidence["packing_review"]["available"]:
        route = routes.setdefault(alternative["selected_mpn"], {})
        route["alternative_packing_url"] = alternative["url"]
        route["order_note"] = (route.get("order_note", "") + f' {alternative["provider"]} also lists '
                               f'{alternative["alternate_mpn"]} in different packing. '
                               f'Minimum {alternative["minimum_pcs"]}.').strip()
    with (HERE / "current-parts.csv").open(newline="") as stream:
        rows = build(csv.DictReader(stream), {offer["mpn"]: offer for offer in offers}, routes, decisions)
    with (HERE / "current-purchase.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    write_mainland_import(rows)
    print(len(rows), "purchase or hold lines for", sum(row["circuit_quantity"] for row in rows), "positions")


if __name__ == "__main__":
    main()
