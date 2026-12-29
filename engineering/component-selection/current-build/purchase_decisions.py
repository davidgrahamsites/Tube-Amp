"""Read exact mainland offers explicitly selected for the prototype purchasing sheet."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def selected_offers(decisions):
    records = {}
    sources = {}
    for decision in decisions["exceptions"]:
        filename = decision.get("offer_evidence")
        if filename is None:
            continue
        if filename not in sources:
            evidence = json.loads((HERE / filename).read_text())["selected_mainland"]
            candidates = [evidence] if isinstance(evidence, dict) else evidence
            sources[filename] = {part["mpn"]: part for part in candidates}
        mpn = decision["current_part"]
        if mpn not in sources[filename]:
            raise ValueError(f"Missing exact offer for {decision['reference']} in {filename}")
        local = sources[filename][mpn]
        if mpn in records and records[mpn] != local:
            raise ValueError(f"Conflicting selected offers for {mpn}")
        records[mpn] = local
    return records


def reviewed_positions(positions, decisions):
    """Include original selections, approved purchases and explicit zero-quantity decisions."""
    additions = {(item["board"], item["reference"]): item["current_part"]
                 for item in decisions["exceptions"] if item.get("include_in_order")}
    selected = []
    for row in positions:
        key = (row["board"], row["reference"])
        if key in additions:
            if not additions[key] or row["current_part"] != additions.pop(key):
                raise ValueError(f"Review the order identity at {key}")
            selected.append(row)
        elif row["base_selected_part"] or row["status"].startswith("Do not fit:"):
            selected.append(row)
    if additions:
        raise ValueError(f"Purchase positions missing from current drawings: {sorted(additions)}")
    return selected


def stock_input_digest(rows):
    """Fingerprint the supplier inputs independently of the zero-order design rows."""
    stocked = [row for row in rows if row["retail_status"] == "Enough shown"]
    payload = json.dumps(stocked, sort_keys=True, separators=(",", ":")).encode()
    return sha256(payload).hexdigest()
