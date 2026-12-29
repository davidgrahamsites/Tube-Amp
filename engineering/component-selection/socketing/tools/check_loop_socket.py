"""Check a removable DIP-8 socket at the existing U901 pin centers, without saving a board."""
from hashlib import sha256
import json
from math import hypot
from pathlib import Path
import re

import pcbnew as pcb


MODULE = Path(__file__).resolve().parents[1]
ENGINEERING = MODULE.parents[1]
BOARDS = ENGINEERING / "whole-amp/three-board-layout/boards"
LIBRARY = MODULE.parent / "footprints/Renegade_Selected.pretty"
SOCKET = "TE_1-2199298-2_DIP8_Socket"
LOCATIONS = {"Main": ("U900", "U901"), "PowerControl": ("U1", "U2"), "Reverb": ("U10", "U11", "U12")}


def pads_by_number(footprint):
    return {pad.GetNumber(): pad for pad in footprint.Pads()}


def outline_points(area):
    contour = area.Outline(0)
    return [[pcb.ToMM(contour.CPoint(i).x), pcb.ToMM(contour.CPoint(i).y)] for i in range(contour.PointCount())]


def box_gap(first, second):
    dx = max(0, first.GetLeft() - second.GetRight(), second.GetLeft() - first.GetRight())
    dy = max(0, first.GetTop() - second.GetBottom(), second.GetTop() - first.GetBottom())
    return hypot(dx, dy) / 1e6


def socket_overlay(board, rules_file):
    existing = board.FindFootprintByReference("U901")
    sample = pcb.FootprintLoad(str(LIBRARY), SOCKET)
    sample.SetOrientation(existing.GetOrientation())
    sample.SetPosition(existing.GetPosition())
    old = pads_by_number(existing)
    candidate = pads_by_number(sample)
    if old.keys() != candidate.keys() or len(old) != 8:
        raise ValueError("Review the eight socket pins.")
    if board.GetCopperLayerCount() != 2 or board.GetAreaCount():
        raise ValueError("Recheck the copper layers and zone fills.")
    rules = rules_file.read_text()
    gap_rules = {}
    for line in rules.splitlines():
        constraint = re.search(r'\(constraint clearance \(min ([\d.]+)mm\)', line)
        if constraint:
            limit = float(constraint[1])
            for net in re.findall(r"A.NetName == '([^']+)'", line):
                gap_rules[net] = max(gap_rules.get(net, 0), limit)
    if '(rule "Default clearance" (constraint clearance (min 0.25mm)))' not in rules or 5.5 not in gap_rules.values():
        raise ValueError("Review changed Main clearance rules.")
    copper = list(board.GetTracks()) + [pad for pad in board.GetPads()
                                         if pad.GetParentFootprint().GetReference() != "U901"]
    nearest = None
    for number, pad in candidate.items():
        original = old[number]
        if pad.GetPosition() != original.GetPosition():
            raise ValueError(f"Pin {number} moved.")
        for layer in (pcb.F_Cu, pcb.B_Cu):
            shape = pad.GetEffectiveShape(layer)
            for other in copper:
                if not other.IsOnLayer(layer) or other.GetNetCode() == original.GetNetCode():
                    continue
                required = max(0.25, gap_rules.get(original.GetNetname(), 0), gap_rules.get(other.GetNetname(), 0))
                distance = pcb.ToMM(shape.GetClearance(other.GetEffectiveShape(layer)))
                name = (f"{other.GetParentFootprint().GetReference()}.{other.GetNumber()}"
                        if isinstance(other, pcb.PAD) else str(other.m_Uuid.AsString()))
                result = (round(distance-required, 6), distance, required, number, name, other.GetNetname(), board.GetLayerName(layer))
                if nearest is None or result < nearest:
                    nearest = result
    nearest_other_component = nearest
    # Include the eight candidate pads themselves. They replace the old U901 pads in this overlay.
    for left, a in candidate.items():
        for right, b in candidate.items():
            if int(right) <= int(left) or old[left].GetNetCode() == old[right].GetNetCode():
                continue
            distance = pcb.ToMM(a.GetEffectiveShape(pcb.F_Cu).GetClearance(b.GetEffectiveShape(pcb.F_Cu)))
            required = max(0.25, gap_rules.get(old[left].GetNetname(), 0), gap_rules.get(old[right].GetNetname(), 0))
            result = (round(distance-required, 6), distance, required, left, "U901."+right, old[right].GetNetname(), "F.Cu")
            nearest = min(nearest, result)
    courtyard = sample.GetCourtyard(pcb.F_CrtYd)
    bounds = courtyard.BBox()
    obstacles = []
    nearby = {}
    for part in board.GetFootprints():
        if part.GetReference() == "U901" or part.IsFlipped():
            continue
        court = part.GetCourtyard(pcb.F_CrtYd)
        box = court.BBox() if court.OutlineCount() else part.GetBoundingBox(False, False)
        if court.OutlineCount():
            gap = round(pcb.ToMM(courtyard.GetClearance(court)), 4)
            if gap < 1.0:
                if court.OutlineCount() != 1:
                    raise ValueError("Check multi-part nearby courtyard.")
                nearby[part.GetReference()] = outline_points(court)
        else:
            gap = round(box_gap(bounds, box), 4)
            if gap < 1.0:
                raise ValueError("Missing nearby courtyard at " + part.GetReference())
        obstacles.append((gap, part.GetReference()))
    columns = ("margin_mm", "distance_mm", "rule_mm", "pin", "neighbor", "neighbor_net", "layer")
    return {"coincident_numbered_pad_centers": len(old),
            "nearest_external_copper_by_rule_margin": dict(zip(columns, nearest_other_component)),
            "courtyard_polygons_mm": {"candidate": outline_points(courtyard),
                          "existing": outline_points(existing.GetCourtyard(pcb.F_CrtYd)),
                          "nearby": nearby},
            "pads_mm": {num: [pcb.ToMM(p.GetPosition().x), pcb.ToMM(p.GetPosition().y)] for num,p in old.items()},
            "worst_copper":dict(zip(columns, nearest)),
            "nearest_front_clearance_mm_then_reference":sorted(obstacles)[:3],
            "limits":"XY overlay only. No copper or board edits. Inspect actual IC, body, leads, underside, panel clearance and extraction path before release."}


def main():
    sites = {}
    inputs = {}
    for name, refs in LOCATIONS.items():
        source = BOARDS / f"Renegade_{name}.kicad_pcb"
        board = pcb.LoadBoard(str(source))
        inputs[str(source.relative_to(ENGINEERING))] = sha256(source.read_bytes()).hexdigest()
        for ref in refs:
            fp = board.FindFootprintByReference(ref)
            pads = list(fp.Pads())
            sites[f"{name}.{ref}"] = dict(chip=fp.GetValue(), footprint=fp.GetFPIDAsString(),
                                           pins=len(pads), drill_mm=sorted({pcb.ToMM(p.GetDrillSize().x) for p in pads}))
        if name == "Main":
            rules = source.with_suffix(".kicad_dru")
            inputs[str(rules.relative_to(ENGINEERING))] = sha256(rules.read_bytes()).hexdigest()
            overlay = socket_overlay(board, rules)
    lib = LIBRARY / (SOCKET + ".kicad_mod")
    inputs[str(lib.relative_to(ENGINEERING))] = sha256(lib.read_bytes()).hexdigest()
    result = {"native_sha256":inputs, "sites":sites, "U901_TE_overlay":overlay}
    output = MODULE / "results/loop-socket-fit.json"
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps(overlay, ensure_ascii=False))


if __name__ == "__main__":
    main()
