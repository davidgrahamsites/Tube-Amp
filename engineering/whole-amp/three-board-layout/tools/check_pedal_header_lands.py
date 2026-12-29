"""CB-457. Screen the two pedal headers on the frozen Power and Control board."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import pcbnew as pcb


MODULE = Path(__file__).resolve().parents[1]
REVIEW = MODULE / "review"
BOARD = MODULE / "boards/Renegade_PowerControl.kicad_pcb"
REFERENCES = ("JC023", "JC025")
FR4_HOLE_MM = (0.80, 0.85)  # JST, two circuits, measured after plating.
SHOP_RING_MM = 0.254        # JLCPCB, 2 oz outer copper.


def copper_gaps(board, targets):
    pads = list(board.GetPads())
    tracks = list(board.GetTracks())
    rules = BOARD.with_suffix(".kicad_dru").read_text()
    high_nets = set(re.findall(r"A.NetName == '([^']+)'", rules))
    if ('(min 5.5mm)' not in rules or '(min 0.25mm)' not in rules or not high_nets
            or board.GetAreaCount() or board.GetCopperLayerCount() != 2):
        raise ValueError("Review copper objects, layer set and clearance rules for this board.")
    rows = []
    other_copper = pads + tracks
    for pad in targets:
        nearest = {}
        for layer in (pcb.F_Cu, pcb.B_Cu):
            shape = pad.GetEffectiveShape(layer)
            for other in other_copper:
                if other.GetNetCode() == pad.GetNetCode() or not other.IsOnLayer(layer):
                    continue
                if isinstance(other, pcb.PAD):
                    kind = "pad"
                    name = other.GetParentFootprint().GetReference() + "." + other.GetNumber()
                else:
                    kind = "track_or_via"
                    name = str(other.m_Uuid.AsString())
                if other.GetNetname() in high_nets:
                    kind = "high_voltage"
                distance = pcb.ToMM(shape.GetClearance(other.GetEffectiveShape(layer)))
                entry = (distance, name, other.GetNetname(), board.GetLayerName(layer))
                if kind not in nearest or entry < nearest[kind]:
                    nearest[kind] = entry
        if set(nearest) != {"pad", "track_or_via", "high_voltage"}:
            raise ValueError("Missing neighbor class for a header pad")
        rows.append({"pad": pad.GetParentFootprint().GetReference() + "." + pad.GetNumber(),
                     "net": pad.GetNetname(), "neighbors": {
                         kind: {"gap_mm": gap, "item": name, "net": net, "layer": layer,
                                "rule_mm": 5.5 if kind == "high_voltage" else 0.25}
                         for kind, (gap, name, net, layer) in sorted(nearest.items())}})
    return sorted(rows, key=lambda row: row["pad"])


def check_native_rules(proposed, calculated_gap):
    """Compare copies using normal project rules and a deliberately tight JC025 rule."""
    cli = os.environ.get("KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
    with TemporaryDirectory() as scratch:
        path = Path(scratch) / BOARD.name
        shutil.copyfile(BOARD.with_suffix(".kicad_pro"), path.with_suffix(".kicad_pro"))
        rules = BOARD.with_suffix(".kicad_dru").read_text()
        probe = """
(rule "CB457 clearance probe"
 (condition "A.memberOfFootprint('JC025') || B.memberOfFootprint('JC025')")
 (constraint clearance (min 0.49mm)))
"""
        results = {}
        for label in ("saved", "proposed", "tight_rule"):
            if label == "saved":
                shutil.copyfile(BOARD, path)
            elif label == "proposed":
                pcb.SaveBoard(str(path), proposed)
            path.with_suffix(".kicad_dru").write_text(rules + (probe if label == "tight_rule" else ""))
            report = path.with_suffix(".json")
            subprocess.run([cli, "pcb", "drc", "--all-track-errors", "--severity-all",
                            "--format", "json", "-o", str(report), str(path)], check=True,
                           capture_output=True)
            native = json.loads(report.read_text())
            findings = native["violations"]
            results[label] = {"opens": len(native["unconnected_items"]),
                              "findings": dict(sorted(Counter(row["type"] for row in findings).items()))}
        hits = [row for row in findings if "CB457 clearance probe" in row["description"]]
        if len(hits) != 1:
            raise ValueError("The deliberate rule change must find one close pair.")
        hit = hits[0]
        reading = re.search(r"actual ([0-9.]+) mm", hit["description"])
        pair = [item["description"] for item in hit["items"]]
        if (not reading or abs(float(reading[1]) - calculated_gap) > 0.00006
                or not any("JC025" in item and "pad 1" in item for item in pair)):
            raise ValueError("Native DRC disagrees with the measured closest gap.")
        results["tight_rule"]["detected_pair"] = pair
        results["tight_rule"]["detected_gap_mm"] = float(reading[1])
        return results


def main():
    identity = sha256(BOARD.read_bytes()).hexdigest()
    baseline = json.loads((REVIEW / "ground-layer-feasibility.json").read_text())
    if identity != baseline["boards"]["PowerControl"]["sha256"]:
        raise ValueError("Recheck CB-451 against the current board.")
    board = pcb.LoadBoard(str(BOARD))
    pads = [pad for ref in REFERENCES for pad in board.FindFootprintByReference(ref).Pads()]
    if len(pads) != 4:
        raise ValueError("Expected the two 2-pin pedal connectors")
    for pad in pads:
        if (pad.GetSize() != pcb.VECTOR2I(1200000, 1750000)
                or pad.GetDrillSize() != pcb.VECTOR2I(750000, 750000)
                or pad.GetOffset() != pcb.VECTOR2I(0, 0)):
            raise ValueError("Saved pad dimensions differ from CB-451")
    results = []
    # In-memory geometry only. The source board is never saved.
    for name, width, hole in [("as_drawn", 1.20, 0.75), ("candidate", 1.50, 0.825)]:
        for pad in pads:
            pad.SetDrillSize(pcb.VECTOR2I(pcb.FromMM(hole), pcb.FromMM(hole)))
            pad.SetSize(pcb.VECTOR2I(pcb.FromMM(width), pcb.FromMM(1.75)))
        rows = copper_gaps(board, pads)
        results.append({"name": name, "land_mm": [width, 1.75], "nominal_hole_mm": hole,
                        "nominal_ring_mm": round((width - hole) / 2, 4),
                        "standard_finished_range_mm": [round(hole - 0.08, 3), round(hole + 0.13, 3)],
                        "pads": rows})
    minimum = min(row["neighbors"]["track_or_via"]["gap_mm"] for row in results[-1]["pads"])
    native = check_native_rules(board, minimum)
    if sha256(BOARD.read_bytes()).hexdigest() != identity:
        raise ValueError("Board identity changed during the check")
    record = {"checkpoint": "CB-457", "source_board_sha256": identity, "kicad": pcb.FullVersion(),
              "hardware_verified": False, "changed_active_board": False,
              "jst_finished_hole_range_mm": FR4_HOLE_MM, "shop_nominal_ring_minimum_mm": SHOP_RING_MM,
              "candidate_ring_at_largest_jst_hole_mm_centered": round((1.50 - FR4_HOLE_MM[1]) / 2, 3),
              "sources": ["https://www.jst.com/resources/faq/", "https://www.jst.com/wp-content/uploads/2021/08/ePH-new.pdf",
                          "https://jlcpcb.com/capabilities/pcb-capabilities"],
              "scope": "Outer pad, via and track copper on the named frozen revision. Same-net copper excluded. No inner plane exists in this board. All rings assume centered holes.",
              "comparisons": results, "temporary_native_rule_check": native}
    output = REVIEW / "pedal-header-lands.json"
    pending = output.with_suffix(".tmp")
    pending.write_text(json.dumps(record, indent=2) + "\n")
    pending.replace(output)
    print(f"Checked {len(pads)} pads. Closest foreign track or via: {minimum:.6f} mm.")


if __name__ == "__main__":
    main()
