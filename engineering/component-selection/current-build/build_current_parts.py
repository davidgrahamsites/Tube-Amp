"""Read the three native boards and both captured schematic roots for purchasing."""
import csv
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from purchase_decisions import selected_offers

import pcbnew

HERE = Path(__file__).resolve().parent
PARTS = HERE.parent
AMP = PARTS.parent / "whole-amp"
LAYOUT = AMP / "three-board-layout"
BOARDS = LAYOUT / "boards"
COLUMNS = (
    "board", "reference", "present_on", "board_value", "schematic_value", "footprint",
    "board_part", "schematic_part", "base_value", "base_selected_part",
    "current_part", "status", "schematic_design_status", "mainland_code", "mainland_url",
)


def board_field(fp, name):
    try:
        return fp.GetFieldText(name)
    except KeyError:
        return ""


def identity(fields):
    return " | ".join(sorted({v for v in fields if v}))


def board_records(path):
    board = pcbnew.LoadBoard(str(path))
    records = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref in records:
            raise ValueError(f"Duplicate {ref} on {path.name}")
        records[ref] = {
            "value": fp.GetValue(),
            "footprint": fp.GetFPIDAsString(),
            "part": identity(board_field(fp, n) for n in ("Selected_MPN", "MPN")),
            "excluded": bool(fp.GetAttributes() & (pcbnew.FP_DNP | pcbnew.FP_EXCLUDE_FROM_BOM)),
        }
    return records


def schematic_records(path, temp):
    cli = shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
    dest = temp / (path.stem + ".xml")
    subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", str(dest), str(path)], check=True, capture_output=True)
    symbols = {}
    for component in ET.parse(dest).findall("components/comp"):
        ref = component.get("ref")
        if ref in symbols:
            raise ValueError(f"Duplicate {ref} in {path.name}")
        fields = {f.get("name"): f.text for f in component.findall("fields/field")}
        symbols[ref] = {
            "value": component.findtext("value", ""),
            "footprint": component.findtext("footprint", ""),
            "part": identity(fields.get(n) for n in ("Selected_MPN", "MPN")),
            "design_status": fields.get("Design_status") or fields.get("Status") or "",
            "excluded": any(p.get("name") in ("dnp", "exclude_from_bom")
                            for p in component.findall("property")),
        }
    return symbols


def reconcile(board, ref, fp, symbol, base, base_value, decision):
    bv, sv = fp.get("value", ""), symbol.get("value", "")
    bp, sp = fp.get("part", ""), symbol.get("part", "")
    package = fp.get("footprint") or symbol.get("footprint", "")
    current_value = bv or sv
    native = bp or sp
    base_part = base.get("selected_mpn", "")
    current = ""
    if fp and symbol and (bv != sv or fp["footprint"] != symbol["footprint"]):
        state = "Hold: native value or footprint conflict"
    elif (bp and sp and bp != sp) or " | " in native:
        state = "Hold: native manufacturer numbers conflict"
    elif fp.get("excluded") or symbol.get("excluded") or package.startswith("MountingHole:"):
        state = "Excluded or mechanical feature"
    elif fp and package == "Renegade_Whole:WirePad_1.3mm":
        if base_part or native or decision:
            raise ValueError(f"Review {board} {ref}: a purchase identity was assigned to a bare wire land")
        state = "Board wiring: solder wire to plated hole; no purchased component"
    elif decision:
        if (base_part, base_value, current_value, native) != tuple(decision["expected"]):
            raise ValueError(f"Review {board} {ref}: source changed since purchasing decision")
        if "expected_footprint" in decision and package != decision["expected_footprint"]:
            raise ValueError(f"Review {board} {ref}: the footprint differs from the purchase decision")
        current, state = decision["current_part"], decision["status"]
    elif not (fp or symbol):
        state = "Register only: check chassis or later drawing"
    elif base_part and ((base_value != current_value) or (native and native != base_part)):
        state = "Hold: base register differs from current drawing"
    elif native:
        current = native
        state = "Matches base selection" if native == base_part else "Part named in current drawing"
    elif base_part:
        state = "Base selection only: native part number missing"
    else:
        state = "No exact part recorded"
    location = ("Board and schematic" if fp and symbol else
                "Board" if fp else "Schematic" if symbol else "Base register")
    return dict(board=board, reference=ref, present_on=location, board_value=bv, schematic_value=sv,
                footprint=package, board_part=bp, schematic_part=sp, base_value=base_value,
                base_selected_part=base_part, current_part=current, status=state,
                schematic_design_status=symbol.get("design_status", ""))


def apply_wiring_records(rows, plan, control):
    """Resolve parts documented at the tube sockets and in the switch design."""
    switch_part = control["selected_part"]["mpn"]
    for row in rows:
        ref = row["reference"]
        if ref in ("R36", "R37"):
            location = plan["chassis_parts"][ref]
            if (row["present_on"] != "Base register" or "mount at socket control-grid pin" not in location
                    or row["base_value"] != plan["components"][ref]["value"]):
                raise ValueError(f"Check the socket wiring for {ref}")
            row.update(board="EL34 sockets", present_on="Chassis wiring plan",
                       current_part=row["base_selected_part"], status="Socket-mounted base selection")
        if ref in control["refs"]:
            if (row["board"] != "PowerControl" or row["base_selected_part"] != switch_part
                    or row["board_value"] != "10k" or row["schematic_value"] != row["board_value"]
                    or row["footprint"] != "Renegade_Selected:Yageo_RT0603_IPC_Nominal"
                    or row["status"] not in ("Matches base selection", "Base selection only: native part number missing")):
                raise ValueError(f"Check the switch design record for {ref}")
            row.update(current_part=switch_part, status="Switch design record confirms base selection")


def main():
    register = PARTS / "coverage.json"
    circuit = AMP / "reverb-600/circuit.json"
    base = {r: g for g in json.loads(register.read_text()) for r in g["refs"]}
    values = {c["reference"]: c["value"] for c in json.loads(circuit.read_text())["components"]}
    corrections = HERE / "current-decisions.json"
    decisions = json.loads(corrections.read_text())
    by_position = {(d["board"], d["reference"]): d for d in decisions["exceptions"]}
    catalog = PARTS / "evidence/selected-mainland-listings.json"
    listings = {d["mpn"]: (d["code"], d["url"]) for d in json.loads(catalog.read_text())["rows"]}
    supplements = HERE / "supply-routes.json"
    for part in json.loads(supplements.read_text())["parts"]:
        mainland = part["mainland_lcsc"]
        listings[part["mpn"]] = (mainland["sku"], mainland["catalog_url"])
    files = [register, circuit, corrections, catalog, supplements]
    for part, offer in selected_offers(decisions).items():
        listings[part] = (offer["sku"], offer["catalog_url"])
    for decision in decisions["exceptions"]:
        if "offer_evidence" in decision:
            files.append(HERE / decision["offer_evidence"])
        if "decision_evidence" in decision:
            files.append(HERE / decision["decision_evidence"])
    rows, seen, board_counts, symbol_counts = [], set(), {}, {}
    with TemporaryDirectory() as tmp:
        for name in ("Main", "PowerControl", "Reverb"):
            path = BOARDS / f"Renegade_{name}.kicad_pcb"
            files.append(path)
            footprints = board_records(path)
            board_counts[name] = len(footprints)
            schematic = path.with_suffix(".kicad_sch")
            symbols = {}
            if schematic.exists():
                files.append(schematic)
                sheets = LAYOUT / ("main-sheets" if name == "Main" else "power-sheets")
                files.extend(sorted(sheets.glob("*.kicad_sch")))
                symbols = schematic_records(schematic, Path(tmp))
                symbol_counts[name] = len(symbols)
            for ref in sorted(footprints.keys() | symbols.keys()):
                if ref in base and ref in seen:
                    raise ValueError(f"Base reference appears on multiple boards: {ref}")
                rows.append(reconcile(name, ref, footprints.get(ref, {}), symbols.get(ref, {}),
                                      base.get(ref, {}), values.get(ref, ""), by_position.get((name, ref))))
                seen.add(ref)
    for ref in sorted(set(base) - seen):
        rows.append(reconcile("", ref, {}, {}, base[ref], values[ref], None))
    plan = AMP / "board-plan.json"
    control = AMP / "control-switching/results/debounce-input/sources.json"
    apply_wiring_records(rows, json.loads(plan.read_text()), json.loads(control.read_text()))
    files.extend((plan, control))
    indexed = {(row["board"], row["reference"]) for row in rows}
    if not by_position.keys() <= indexed:
        raise ValueError("Purchase decision lacks its board reference")
    for row in rows:
        row["mainland_code"], row["mainland_url"] = listings.get(row["current_part"], ("", ""))
    with (HERE / "current-parts.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    selected = [row for row in rows if row["base_selected_part"]]
    report = {"checkpoint": decisions["checkpoint"], "kicad_version": pcbnew.Version(),
              "boards": board_counts, "schematic_symbols": symbol_counts, "rows": len(rows),
              "base_selected_positions": len(selected),
              "base_position_dispositions": dict(Counter(row["status"] for row in selected)),
              "exceptions": [row for row in selected if row["status"] != "Matches base selection"],
              "source_sha256": {str(f.relative_to(PARTS.parents[1])): sha256(f.read_bytes()).hexdigest()
                                for f in sorted(set(files))}}
    (HERE / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["boards"], report["schematic_symbols"], report["base_position_dispositions"])


if __name__ == "__main__":
    main()
