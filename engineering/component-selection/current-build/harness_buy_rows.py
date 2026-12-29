"""Combine the switch, effects, supply and inter-board audio cable parts into one order."""
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def switch_uses(record, part):
    for reference, quantity in part["fit_pcs_by_position"].items():
        port = record["positions"][reference]
        pins = ", ".join(f"{i} {port[f'pin{i}']['net']}" for i in (1, 2))
        yield f"PowerControl {reference} {port['purpose']} (pins {pins})", quantity


def pedal_uses(record, part):
    for port in record["interfaces"]:
        if part["mpn"] in (port["housing"], port["contact"]):
            pins = ", ".join(f"{pin} {net}" for pin, net, *_ in port["pinout"])
            quantity = port["contact_count"] if part["mpn"] == port["contact"] else 1
            yield f"Main {port['reference']} (pins {pins})", quantity


def interboard_uses(record, part):
    for cable in record["interfaces"]:
        if cable["wire_side_plug"] == part["mpn"]:
            pins = ", ".join(f"{pin} {net or 'unwired'}" for pin, net, _ in cable["pinout"])
            for end in (cable["source"], cable["destination"]):
                yield f"{end.replace(':', ' ')} (pins {pins})", part["fit_pcs_by_position"][end]


def bank_return_uses(record, part):
    for position, quantity in part["fit_pcs_by_position"].items():
        yield f"{position.replace(':', ' ')} (1 midpoint ground, 2 raw negative)", quantity


def reverb_uses(record, part):
    for position, quantity in part["fit_pcs_by_position"].items():
        board, reference = position.split(":")
        pins = record["interfaces"][reference]["pinout"]
        labels = ", ".join(f"{pin} {net}" for pin, net in sorted(pins.items(), key=lambda item: int(item[0])))
        yield f"{board} {reference} ({labels})", quantity


def cable_rows():
    grouped = defaultdict(list)
    sku_by_part = {}
    sources = (("switch-harness-parts.json", switch_uses),
               ("pedal-harness-parts.json", pedal_uses),
               ("panel-board-connectors.json", interboard_uses),
               ("aux-bank-connector-parts.json", bank_return_uses),
               ("spring-tank-header-parts.json", reverb_uses),
               ("reverb-supply-header-parts.json", reverb_uses))
    for filename, read_uses in sources:
        record = json.loads((HERE / filename).read_text())
        for part in record["cable_parts"]:
            mpn, sku = part["mpn"], part["sku"]
            if sku_by_part.setdefault(mpn, sku) != sku:
                raise ValueError(f"Conflicting supplier codes for {mpn}")
            uses = list(read_uses(record, part))
            if not uses or sum(quantity for _, quantity in uses) != part["fit_pcs"]:
                raise ValueError(f"Cable allocation mismatch for {mpn} in {filename}")
            grouped[sku].append((part, uses))

    rows = []
    for sku, entries in grouped.items():
        first = entries[0][0]
        fields = ("mpn", "manufacturer", "catalog_url", "minimum_pcs", "order_step_pcs")
        if any(p[key] != first[key] for p, _ in entries for key in fields):
            raise ValueError(f"Conflicting identity or retail pack for {sku}")
        minimum, step = first["minimum_pcs"], first["order_step_pcs"]
        if minimum < 1 or step < 1 or minimum % step:
            raise ValueError(f"Invalid retail pack size for {sku}")
        uses = [entry for _, allocations in entries for entry in allocations]
        fitted = sum(quantity for _, quantity in uses)
        ordered = max(minimum, ((fitted + step - 1) // step) * step)
        latest = max((p for p, _ in entries), key=lambda p: p["retrieved_utc"])
        if latest["guangdong_loose_pcs"] + latest["jiangsu_loose_pcs"] < ordered:
            raise ValueError(f"Insufficient loose stock for {sku}: need {ordered}")
        # The switch record supplies a description without a harness-specific quantity.
        description = first["description"]
        references = " / ".join(f"{name} × {quantity}" for name, quantity in uses)
        rows.append(dict(stage="harness", item=description, part=first["mpn"], supplier_code=sku,
                         use=fitted, order=ordered, references=references, supplier="Mainland LCSC",
                         url=first["catalog_url"], notes=f"Retail minimum {minimum} pieces, in steps of {step}."))
    return rows
