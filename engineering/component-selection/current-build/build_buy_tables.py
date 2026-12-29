"""Build offline shopping tables from the active prototype selection and the retail stock check."""
import csv
import json
from urllib.parse import urlsplit
from collections import defaultdict
from html import escape
from pathlib import Path

from board_order_holds import board_hold_rows
from harness_buy_rows import cable_rows
from purchase_decisions import reviewed_positions
from purchase_ratings import include_part_ratings
from revision_hold import apply_review

HERE = Path(__file__).resolve().parent
FIELDS = ("stage", "item", "part", "supplier_code", "references", "use", "order",
          "supplier", "url", "alternate_url", "notes")
MUTE_STAGES = ("central_timing", "gate_monitors", "shunt_closure")
OFFER_NOTE_STAGES = ("filter_caps", "speaker_load", "powered_load", "chassis", "speaker_transformers", "mains_supplies", "mains_entry", "panel_controls", "reservoir_trial", "spring_drive_trial", "wet_clamp_sample", "tone_cap_samples", "u3_reset_trial", "clean_tone_trial", "return_bridge", "bench_platform", "footswitch", "heater_divider")
TABLES = ("filter_caps", "speaker_load", "powered_load", "single_filter_trial", "passive_filter_trial", *MUTE_STAGES, "heater_divider", "return_bridge", "bench_platform", "footswitch", "fixture", "filter_loads", "return_gain", "charging_samples", "reservoir_trial", "spring_drive_trial", "wet_clamp_sample", "tone_cap_samples", "u3_reset_trial", "clean_tone_trial", "panel_controls", "mains_supplies", "mains_entry", "speaker_transformers", "chassis", "harness", "panel_audio", "ic_sockets", "board", "imports", "holds", "do_not_fit", "later")
IMPORTS = {
    "FMP200JR-52-220K": ("Mouser China", "https://www.mouser.cn/ProductDetail/YAGEO/FMP200JR-52-220K?qs=EiYF7fRZytzkQXFXWkUqxQ%3D%3D",
                         "https://www.digikey.cn/zh/products/detail/yageo/FMP200JR-52-220K/9110247"),
    "MBB02070C1374FC100": ("Mouser China", "https://www.mouser.cn/ProductDetail/Vishay-Beyschlag/MBB02070C1374FC100?qs=sGAEpiMZZMsPqMdJzcrNwoMVoLRhO46JchWXGziZ7sZuS%2Fv%252BD1RhFg%3D%3D", ""),
}
# In three positions the selected device has changed since the board was saved.
DESCRIPTIONS = {
    "22232051": "Reverb power and K3 coil, five-pin Molex KK friction-lock header",
    "B2P-VH-B(LF)(SN)": "JST two-pin raw negative and signal-ground header",
    "224CL0045": "Spring tank drive capacitor, 2.2 µF film, 63 V",
    "1766770": "Phoenix Contact two-pole vertical header, 7.62 mm, recovered audio",
    "1766783": "Phoenix Contact three-pole vertical header, 7.62 mm, mixed audio",
    "FMP200JR-52-560R": "560 Ω, 2 W resistor", "MF0204FTE52-4K7": "4.7 kΩ resistor",
    "MMBT5551LT1G": "NPN relay driver transistor", "MBB02070C1374FC100": "1.37 MΩ, 0.6 W resistor",
    "FMP200JR-52-220K": "220 kΩ, 2 W resistor", "AO3400A": "N-channel MOSFET",
    "PR01000108200FA100": "820 Ω, 1 W, 1% resistor",
    "PR01000103302FA100": "33 kΩ, 1 W, 1% resistor",
    "PR01000104700FA100": "470 Ω, 1 W, 1% resistor",
    "BAT43": "Axial switch-input clamp diode",
    "STPST10H100SB-TR": "100 V auxiliary bridge rectifier",
    "1N4007RLG": "Rectifier diode", "1N4148TR": "Small-signal switching diode",
    "BY255P-E3/54": "Rectifier diode", "G5V-2-H1 DC12": "12 V DC signal relay, two changeover contacts",
    "3296W-1-104LF": "100 kΩ send level trimmer", "3296W-1-503LF": "50 kΩ bias trimmer",
    "OPA2134PA": "Dual audio op-amp", "SN74HC14N": "Six Schmitt-trigger inverters",
    "SN74HC74N": "Dual D-type flip-flop",
    "B2B-EH-A(LF)(SN)": "JST EH two-pin spring tank input header",
    "B2B-PH-K-S(LF)(SN)": "JST PH two-pin board header",
    "B2B-XH-A(LF)(SN)": "JST XH two-pin board header",
    "B5B-XH-A(LF)(SN)": "JST XH five-pin board header",
    "B3B-XH-A(LF)(SN)": "JST XH three-pin board header",
}
FIXTURE_PARTS = {
    "C728645": "Light-load resistor", "C870632": "Heavy-load resistor",
    "C2083745": "Check-load resistor", "C527295": "Check-load capacitor",
    "C511023": "Current-sense resistor",
}
SUPPLIERS = {
    "www.lcsc.com": "LCSC Global", "www.micsig.com.cn": "Micsig China", "www.digikey.cn": "DigiKey China", "item.szlcsc.com": "Mainland LCSC",
    "www.mableaudio.com": "Mable Audio", "altransfo.en.made-in-china.com": "AL TRANSFO",
    "item.taobao.com": "Taobao", "digilent.com": "Digilent", "www.dfzk.com": "DFZK",
    "www.chipquik.com": "Chip Quik", "www.mouser.cn": "Mouser China", "www.mouser.com": "Mouser US",
}


def read_csv(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def describe(mpn, position):
    if mpn in DESCRIPTIONS:
        return DESCRIPTIONS[mpn]
    unit = {"R": "Ω", "C": "F"}[position["reference"][0]]
    name = {"Ω": "resistor", "F": "capacitor"}[unit]
    value = position["board_value"]
    suffix = {"p": "p", "n": "n", "u": "µ", "k": "k", "M": "M"}.get(value[-1])
    amount = value[:-1] if suffix else value
    return f"{amount} {suffix or ''}{unit} {name}"


def board_rows(stock):
    decisions = json.loads((HERE / "current-decisions.json").read_text())
    buffer = json.loads((HERE / "loop-buffer-parts.json").read_text())
    bypass = json.loads((HERE / "buffer-bypass-parts.json").read_text())
    upper = json.loads((HERE / "ordinary-divider-parts.json").read_text())
    imported = buffer["selected_imports"] + upper["selected_imports"]
    import_offers = {part["mpn"]: part for part in imported}
    descriptions = {part["mpn"]:part["item"] for part in
                    buffer["selected_mainland"] + imported + bypass["selected_mainland"]}
    positions = {r["reference"]: r for r in reviewed_positions(read_csv("current-parts.csv"), decisions)}
    partial_holds = []
    for source in read_csv("current-purchase.csv"):
        mpn = source["current_part"]
        refs = source["references"].split(";")
        grouped = defaultdict(list)
        for ref in refs:
            pos = positions[ref]
            if pos["current_part"] != mpn:
                raise ValueError(f"Part mismatch at {ref}")
            grouped[pos["board"]].append(ref)
        row = dict(part=mpn, references=" / ".join(f"{b} {', '.join(items)}" for b, items in grouped.items()))
        if source["retail_status"] == "Do not fit":
            if mpn or int(source["circuit_quantity"]):
                raise ValueError(f"Retired position has fitted demand at {refs}")
            partial_holds.append(dict(row, stage="do_not_fit", item="Retired circuit position", use=0, order=0, notes=source["review"]))
            continue
        if not mpn:
            partial_holds.append(dict(row, stage="holds", item="Unresolved position", use="", order="0",
                                      notes=source["review"].removeprefix("Hold: ")))
            continue
        fit = int(source["circuit_quantity"])
        if fit != len(refs):
            raise ValueError(f"Incorrect fitted count for {mpn}")
        description = descriptions.get(mpn) or describe(mpn, positions[refs[0]])
        listed = stock[source["mainland_code"]] if source["mainland_code"] else None
        if listed and (listed["mpn"] != mpn or listed["fit"] != fit):
            raise ValueError(f"Retail stock record mismatch for {mpn}")
        if mpn in import_offers and (listed is None or not listed["enough_for_purchase"]):
            offer = import_offers[mpn]
            if offer["fitted_pcs"] != fit or offer["minimum_pcs"] != 1 or offer["order_step_pcs"] != 1:
                raise ValueError(f"Review the import quantity for {mpn}")
            yield dict(row, stage="imports", item=description, use=fit, order=fit, supplier=offer["supplier"],
                       supplier_code=offer["sku"], url=offer["catalog_url"], notes=offer["notes"])
            continue
        if not source["mainland_code"]:
            url = source["supplier_route"]
            seller = SUPPLIERS.get(urlsplit(url).hostname)
            if not seller or not url:
                raise ValueError(f"Missing supplier for {mpn}")
            yield dict(row, stage="imports", item=description, use=fit,
                       order=fit, supplier=seller, url=url, notes=source["review"])
            continue
        listing = stock[source["mainland_code"]]
        row.update(item=description, use=fit)
        if listing["enough_for_purchase"]:
            yield dict(row, stage="board", order=listing["purchase_pcs"], supplier_code=listing["code"],
                       supplier="Mainland LCSC", url=listing["url"])
        else:
            seller, url, alternate = IMPORTS[mpn]
            yield dict(row, stage="imports", order=fit, supplier=seller, url=url, alternate_url=alternate,
                       notes=f"Mainland LCSC {listing['code']} has insufficient stock. Ask for cut tape. Confirm China checkout price and delivery." + (" One pair covers the plate bleeder in either reviewed circuit." if mpn == "FMP200JR-52-220K" else ""))

    yield from board_hold_rows(partial_holds)


def fixture_and_equipment_rows(stock):
    for source in read_csv("1608a-test-bom.csv"):
        action, when = source["Action"], source["When"]
        part_info = source["Exact part or capability"]
        part, sep, code = part_info.rpartition(" / C")
        url = source["Source URL"]
        row = dict(item=source["Item"], part=part_info, use=source["Use quantity"],
                   order=source["Order quantity if buying"], url=url,
                   supplier=SUPPLIERS.get(urlsplit(url).hostname, ""),
                   notes=source["Notes"])
        if when == "Reusable winding test load":
            part, code = part_info.rsplit(" / ", 1)
            yield dict(row, stage="powered_load", part=part, supplier_code=code)
            continue
        if sep:
            code = "C" + code
            stage = {"First gain test": "fixture", "Optional three-load filter test": "filter_loads"}.get(when, "later")
            row.update(stage=stage, part=part, supplier_code=code, notes=f"{when}. {row['notes']}")
            if code in FIXTURE_PARTS:
                row["item"] = f"{FIXTURE_PARTS[code]}, {row['item']}"
            if code in stock:
                listing = stock[code]
                if not listing["enough_for_purchase"] or listing["fit"] != int(row["use"]) or listing["mpn"] != part:
                    raise ValueError(f"Check the bench order for {code}")
                row.update(order=listing["purchase_pcs"], url=listing["url"])
        else:
            stage = "transformer options" if "transformer" in source["Item"].lower() else "equipment"
            row.update(stage=stage, notes=f"{action}. {row['notes']}")
            if stage == "transformer options" and action not in {"Ordered", "Received"}:
                row["order"] = "Alternate only"
        yield row


def independent_samples():
    """Small optional fixtures that can be prepared apart from the transformer."""
    bank = json.loads((HERE / "aux-bank-connector-parts.json").read_text())
    probe = bank["shop_instrument"]
    yield dict(stage="optional bench equipment", item="Recording scope current probe for bank charging",
               part=probe["mpn"], use=1, order="Defer until charging test", supplier=probe["manufacturer"],
               url=probe["catalog_url"], references="JC021 charging lead", notes=probe["job"])
    for part in bank["charging_samples"]:
        yield dict(stage="charging_samples", item=part["item"], part=part["mpn"],
                   supplier_code=part["sku"], use=part["fit_pcs"], order=part["purchase_pcs"],
                   supplier="Mainland LCSC", url=part["catalog_url"], references="PowerControl JC021",
                   notes="One mated sample to check the charging path and plug fit.")
    gain = json.loads((HERE / "return-gain-fixture-parts.json").read_text())
    for part in gain["parts"]:
        yield dict(stage="return_gain", item=part["item"], part=part["mpn"], supplier_code=part["sku"],
                   use=part["fit_pcs"], order=part["purchase_pcs"], supplier="Mainland LCSC",
                   url=part["catalog_url"], references=part["reference"],
                   notes=f'{part["package"]}. Loose U901 gain fixture after the transformer test.')
    mute = json.loads((HERE / "mute-bench-parts.json").read_text())
    for stage in MUTE_STAGES:
        for part in mute[stage]["parts"]:
            offer = part["offer"]
            yield dict(stage=stage, item=part["function"], part=part["mpn"], use=part["fit_pcs"],
                       order=offer["order_pcs"], supplier=offer["supplier"], supplier_code=offer.get("code", ""),
                       url=offer["url"], alternate_url=offer.get("china_order_route", ""),
                       notes=part["package"])
    regulators = json.loads((HERE / "power-control-semiconductor-parts.json").read_text())
    for part in regulators["selected_mainland"]:
        yield dict(stage="regulator sample", item=part["item"], part=part["mpn"], supplier_code=part["sku"],
                   use=part["prototype_pieces"], order=part["order_pieces"], supplier="Mainland LCSC",
                   url=part["catalog_url"], references=part["reference"], notes=part["qualification_scope"])
    bench = json.loads((HERE / "power-rail-filter-parts.json").read_text())["offboard_fixture_options"]
    for ref in ("R17", "R40"):
        offer = bench[ref]["fixture_offer"]
        yield dict(stage="optional bench equipment", item=f"{ref} load resistor on a separate heatsink",
                   part=offer["mpn"], use=1, order=1, references=f"Bench fixture for {ref}",
                   supplier=offer["supplier"], supplier_code=offer["sku"], url=offer["catalog_url"],
                   notes="Use on the separate fixture. Price excludes the heatsink and mounting.")
    feed = json.loads((HERE / "u4-feed-resistor-parts.json").read_text())
    sample = next(p for p in feed["pulse_curve_checks"] if p["mpn"] == feed["sample_number_recommended"])
    yield dict(stage="U4 feed sample", item="3.3 Ω wirewound resistor", part=sample["mpn"],
               supplier_code=sample["sku"], use=2, order=2, supplier="Mainland LCSC", url=sample["catalog_url"],
               notes="Each of the two pieces must measure 3.30–3.40 Ω including meter error. Extra pieces may be needed.")
    sample, = json.loads((HERE / "u5-feed-resistor-parts.json").read_text())["bench_samples"]
    yield dict(stage="U5 feed sample", item="9.1 Ω resistor for the current-limited U5 fixture",
               part=sample["mpn"], supplier_code=sample["sku"], use=2, order=2, references="U5 feed test",
               supplier=sample["supplier"], url=sample["china_catalog_url"], alternate_url=sample["catalog_url"],
               notes="Optional pair on spaced fixture terminals. Insufficient hot continuous rating for the sustained short.")
    replica = json.loads((HERE / "reservoir-replica-parts.json").read_text())
    for part in replica["parts"]:
        yield dict(stage="10 V replica sample", item=f'{part["nominal_uF"]} µF film capacitor',
                   part=part["mpn"], supplier_code=part["sku"], use=part["fit_pcs"], order=part["buy_pcs"],
                   supplier="Mainland LCSC", url=part["catalog_url"],
                   notes="Loose low-voltage replica only. Check existing stock before ordering another pack.")


def load_rows():
    snapshot = json.loads((HERE / "buy-list-stock.json").read_text())
    stock = {r["code"]: r for r in snapshot["rows"]}
    rows = [*fixture_and_equipment_rows(stock), *board_rows(stock), *cable_rows(), *independent_samples()]
    trial = json.loads((HERE / "passive-return-trial-parts.json").read_text())
    standalone = trial["standalone_equalizer"]
    possible = {r["supplier_code"]: r for r in trial["rows"] + standalone["support_rows"]}
    for scenario, stage in (("complete_one_stage_from_empty_cart", "single_filter_trial"),
                            ("passive_only_from_empty_cart", "passive_filter_trial")):
        for sku, minimum in trial["purchase_scenarios"][scenario].items():
            part = possible[sku]
            rows.append(dict(stage=stage, supplier="Mainland LCSC", supplier_code=sku, part=part["part"],
                             item=part.get("item", part["references"]), url=part["url"], use=part["use"],
                             order=minimum, references=part["references"],
                             notes="Standalone filter test. The Mable transformer is needed for the complete return test. Use matching parts on hand before ordering."))
    panel = json.loads((HERE / "panel-audio-parts.json").read_text())
    rows.extend(dict(row, stage="panel_audio") for row in panel["rows"])
    sockets = json.loads((HERE.parent / "socketing/prototype-socket-orders.json").read_text())
    for part in sockets["rows"]:
        rows.append(dict(stage="ic_sockets", item="TE dual-leaf IC socket", part=part["mpn"], references=part["references"],
                         use=part["use"], order=part["purchase_pcs"], supplier="Mainland LCSC", supplier_code=part["code"],
                         url=part["url"], notes="Prototype socket pack. See the U901 fit note before assembly."))
    for filename, section in (
        ("filter-bank-offers.json", "filter_caps"),
        ("speaker-load-offer.json", "speaker_load"),
        ("main-speaker-transformer-offers.json", "speaker_transformers"),
        ("mains-main-transformer-offer.json", "mains_supplies"),
        ("mains-aux-supply-offers.json", "mains_supplies"),
        ("mains-entry-offers.json", "mains_entry"),
        ("panel-control-offers.json", "panel_controls"),
        ("footswitch-interface-parts.json", "footswitch"),
        ("return-bridge-sample-parts.json", "return_bridge"),
        ("parallel-bank-offer.json", "reservoir_trial"),
        ("r605-offer.json", "spring_drive_trial"),
        ("wet-clamp-sample-offer.json", "wet_clamp_sample"),
        ("small-tone-cap-offers.json", "tone_cap_samples"),
        ("u3-reset-carrier-parts.json", "u3_reset_trial"),
        ("return-bench-platform-offers.json", "bench_platform"),
        ("heater-divider-array-parts.json", "heater_divider"),
        ("heater-divider-prototype-parts.json", "heater_divider"),
    ):
        offers = json.loads((HERE / filename).read_text())
        entries = offers["candidates"] if section == "speaker_transformers" else offers["rows"]
        rows.extend(dict(row, stage=section) for row in entries)
        if section == "panel_controls":
            rows.extend(dict(row, stage="clean_tone_trial") for row in offers["clean_tone_prototype"]["rows"])
    for filename in ("chassis-tube-offers.json", "chassis-socket-offers.json"):
        offers = json.loads((HERE / filename).read_text())["chassis_offers"]
        for offer in offers:
            row = {field: offer[field] for field in FIELDS if field in offer}
            row["notes"] = (f'US${offer["unit_usd"]:.2f} each, US${offer["subtotal_usd"]:.2f} '
                            f'before freight and tax. {offer["notes"]}')
            rows.append(dict(row, stage="chassis"))
    rows.extend([
        dict(stage="fit before ordering", item="EL34 retainer", part="EL34R-47MM",
             use=2, order=0, references="V5, V6", supplier="Mable Audio",
             url="https://www.mableaudio.com/en/productview.asp?sid=11917",
             notes="US$7.50 per pack of ten. Check attachment and removal clearance first."),
        dict(stage="fit before ordering", item="Internal guitar speaker", part="Ceramic Chicago 12, 8 Ω, 80 W",
             use=1, order=0, references="J5, S3 at 8 Ω", supplier="Weber Speakers",
             url="https://www.tedweber.com/chi12f/",
             notes="Candidate. Compare the published 273.05 mm cutout with the actual baffle, mounting holes and rear space."),

    ])
    return include_part_ratings(apply_review(rows))


def purchase_link(row):
    if not row.get("url"):
        return "—"
    label = " ".join(filter(None, [row.get("supplier"), row.get("supplier_code")]))
    link = f'<a href="{escape(row["url"], quote=True)}">{escape(label)}</a>'
    if row.get("alternate_url"):
        label = SUPPLIERS.get(urlsplit(row["alternate_url"]).hostname, "Alternate supplier")
        link += f' · <a href="{escape(row["alternate_url"], quote=True)}">{label}</a>'
    return link


def render_tables(rows):
    tables = {}
    for stage in TABLES:
        if stage in ("holds", "do_not_fit"):
            heads = ["Board and position", "Decision", "Design record"]
        else:
            heads = ["Item and part number", "Use", "Order", "Where to buy"]
            if stage in ("board", "imports"):
                heads.append("Board and position")
            if stage == "ic_sockets":
                heads.append("Chip positions")
            if stage in ("panel_audio", "panel_controls"):
                heads.append("Panel position")
            if stage == "harness":
                heads.append("Mating header and cable allocation")
            if stage in OFFER_NOTE_STAGES:
                heads.append("Price and ordering notes")
            if stage == "later":
                heads.append("When to use it")
        body = []
        for row in rows:
            if row["stage"] != stage:
                continue
            if stage in ("holds", "do_not_fit"):
                cells = [escape(row["references"]), escape(row["notes"]), purchase_link(row)]
            else:
                cells = [f'{escape(row["item"])}<br><code>{escape(row["part"])}</code>',
                         escape(str(row["use"])), escape(str(row["order"])), purchase_link(row)]
                if stage in ("board", "imports", "harness", "panel_audio", "panel_controls", "ic_sockets"):
                    cells.append(escape(row["references"]))
                if stage == "later" or stage in OFFER_NOTE_STAGES:
                    cells.append(escape(row["notes"]))
            body.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
        header = "".join(f'<th scope="col">{escape(h)}</th>' for h in heads)
        tables[stage] = f"<table><thead><tr>{header}</tr></thead><tbody>{''.join(body)}</tbody></table>"
    return tables


def main_wire_table():
    lands = json.loads((HERE / "main-bare-solder-lands.json").read_text())
    rows = []
    for land in lands["reference_classification"]:
        pins = ", ".join(land["intended_electrical_endpoints"]) or "Physical return point open"
        cells = (land["reference"], land["native_net"], land["role"], pins)
        rows.append("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in cells) + "</tr>")
    return ("<table><thead><tr><th>Land</th><th>Saved net</th><th>Circuit</th>"
            "<th>Pins on that net</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def write_mainland_import(filename, rows):
    # The store rounds fitted use per set to each SKU's sale unit.
    with (HERE / filename).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("序号", "型号", "封装", "参数/规格", "单套用量", "品牌", "分类", "商品编号", "物料编码", "位号"))
        for number, row in enumerate(rows, 1):
            writer.writerow((number, row["part"], "", "", row["use"], "", "", row["supplier_code"], "", ""))


def write_csvs(rows):
    with (HERE / "buy-list.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    first = [r for r in rows if r["stage"] == "fixture"]
    extra = [r for r in rows if r["stage"] == "filter_loads"]
    write_mainland_import("mainland-return-first.csv", first)
    write_mainland_import("mainland-return-test.csv", extra + first)
    bridge = [r for r in rows if r["stage"] == "return_bridge" and r["supplier"] == "Mainland LCSC"]
    write_mainland_import("mainland-powered-return.csv", bridge)
    write_mainland_import("mainland-harness.csv", (r for r in rows if r["stage"] == "harness"))


if __name__ == "__main__":
    write_csvs(load_rows())
