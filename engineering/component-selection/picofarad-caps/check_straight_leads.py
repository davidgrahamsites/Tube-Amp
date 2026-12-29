"""Check a proposed C9/C15 land against the frozen Main board. KiCad Python, read only."""
import hashlib
import json
from math import hypot
import re
from pathlib import Path

import pcbnew as pcb


HERE = Path(__file__).resolve().parent
BOARD = HERE.parents[2] / "engineering/whole-amp/three-board-layout/boards/Renegade_Main.kicad_pcb"
SITES = ("C9", "C15")
FINISHED_HOLE_MM = 1.40
PAD_WIDTH_MM = 2.30


def clearance_rules():
    """Read the board's minimum copper gaps. These rules are ORs of named nets."""
    rules = []
    for line in BOARD.with_suffix(".kicad_dru").read_text().splitlines():
        if "(constraint clearance " in line:
            nets = set(re.findall(r"[AB]\.NetName == '([^']+)'", line))
            if "(condition" in line and (not nets or "&&" in line):
                raise ValueError("Review changed net condition before using this check.")
            minimum = float(re.search(r"\(constraint clearance \(min ([\d.]+)mm", line)[1])
            rules.append((nets, minimum))
    if not any(not nets and minimum == 0.25 for nets, minimum in rules):
        raise ValueError("Main board default copper spacing changed.")
    return rules


def check_copper(board):
    if board.GetAreaCount() or board.GetCopperLayerCount() != 2:
        raise ValueError("Review all copper layers and zone fills for the new board.")
    copper = list(board.GetPads()) + list(board.GetTracks())
    rules = clearance_rules()
    results = []
    for reference in SITES:
        for pad in board.FindFootprintByReference(reference).Pads():
            if pad.GetShape() != pcb.PAD_SHAPE_CIRCLE or pad.GetSizeX() != pcb.FromMM(2.0):
                raise ValueError("Review the new pad shape before estimating clearance.")
            land = pcb.SHAPE_CIRCLE(pad.GetPosition(), pcb.FromMM(PAD_WIDTH_MM / 2))
            nearest = None
            for layer in (pcb.F_Cu, pcb.B_Cu):
                for other in copper:
                    if other.GetNetCode() == pad.GetNetCode() or not other.IsOnLayer(layer):
                        continue
                    net_pair = {pad.GetNetname(), other.GetNetname()}
                    required = max(v for nets, v in rules if not nets or nets & net_pair)
                    shape = other.GetEffectiveShape(layer)
                    if isinstance(other, pcb.PAD):
                        name = other.GetParentFootprint().GetReference()
                        label = name + "." + other.GetNumber()
                        if name in SITES:
                            shape = pcb.SHAPE_CIRCLE(other.GetPosition(), pcb.FromMM(PAD_WIDTH_MM / 2))
                    else:
                        label = str(other.m_Uuid.AsString())
                    gap = pcb.ToMM(land.GetClearance(shape))
                    item = (round(gap - required, 6), gap, required, label, other.GetNetname(), board.GetLayerName(layer))
                    if nearest is None or item < nearest:
                        nearest = item
            margin, gap, required, neighbour, net, layer_name = nearest
            results.append(dict(pad=f"{reference}.{pad.GetNumber()}", net=pad.GetNetname(),
                                smallest_margin_mm=margin, actual_gap_mm=gap, rule_mm=required,
                                other_item=neighbour, other_net=net, layer=layer_name))
    return results


def main():
    earlier = json.loads((HERE / "cb466-fit.json").read_text())
    digest = hashlib.sha256(BOARD.read_bytes()).hexdigest()
    if digest != earlier["board_sha256"]:
        raise ValueError("Repeat the geometry check on the current board.")
    holes = earlier["hole_check"]
    low, high = holes["finished_hole_range_mm"]
    plus, minus = high - holes["nominal_mm"], holes["nominal_mm"] - low
    wire = max(earlier["kemet"]["wire_diameter_mm"])
    mismatch = holes["kemet_worst_pitch_difference_mm"]
    play = FINISHED_HOLE_MM - minus - wire
    position_error = holes["per_hole_position_tolerance_mm"]
    ring = (PAD_WIDTH_MM - (FINISHED_HOLE_MM + plus)) / 2 - hypot(position_error, position_error)
    result = dict(checkpoint="CB-502", board_sha256=digest, manufacturer_part=earlier["kemet"]["part"],
                  fitted_positions=list(SITES), proposed_hole_mm=FINISHED_HOLE_MM, proposed_pad_mm=PAD_WIDTH_MM,
                  worst_pitch_difference_mm=mismatch, pair_movement_mm=round(play, 6),
                  insertion_margin_mm=round(play-mismatch, 6), conservative_unetched_ring_mm=round(ring, 6),
                  native_pair_margin_mm=round(holes["kemet_available_diametral_mm"]-mismatch, 6),
                  different_net_copper=check_copper(pcb.LoadBoard(str(BOARD))),
                  sources=[earlier["sources"]["kemet_drawing"], earlier["sources"]["shop_tolerance"]],
                  scope="Read-only proposed round lands on both existing copper layers. Check finished joints, final spacing over the board surface, final C2 body, plug access and full DRC before release.")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
