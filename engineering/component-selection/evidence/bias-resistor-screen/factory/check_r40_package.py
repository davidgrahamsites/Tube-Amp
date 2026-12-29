"""Read R40's current footprint and compare the exact TE body and leads."""
import hashlib
import json
import math
from pathlib import Path
import pcbnew

MODULE = Path(__file__).resolve().parents[1]
ROOT = MODULE.parents[3]
BOARD = ROOT / "engineering/whole-amp/three-board-layout/boards/Renegade_PowerControl.kicad_pcb"


def main():
    board = pcbnew.LoadBoard(str(BOARD))
    [footprint] = [f for f in board.GetFootprints() if f.GetReference() == "R40"]
    pads = sorted(footprint.Pads(), key=lambda p:p.GetNumber())
    assert len(pads) == 2
    holes = [pcbnew.ToMM(p.GetDrillSize().x) for p in pads]
    positions = [(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in pads]
    pitch = round(math.dist(*positions),6)
    candidate = dict(part="EP10WSS1K0JBB", body_min_length_mm=39., body_max_length_mm=41.,
                     body_max_diameter_mm=9.5, lead_max_diameter_mm=.80,
                     source="https://www.mouser.cn/datasheet/2/418/9/ENG_DS_9_1773463_6_D1-347514.pdf")
    assert pitch == 15.24 and holes == [.8,.8]
    result = dict(checkpoint="CB-435", reference="R40", native_board=str(BOARD.relative_to(ROOT)),
                  board_sha256=hashlib.sha256(BOARD.read_bytes()).hexdigest(),
                  footprint=footprint.GetFPIDAsString(), nets=[p.GetNetname() for p in pads],
                  pad_pitch_mm=pitch, nominal_drills_mm=holes,candidate=candidate,
                  minimum_body_excess_over_pitch_mm=candidate["body_min_length_mm"]-pitch,
                  nominal_diametral_drill_allowance_mm=min(holes)-candidate["lead_max_diameter_mm"],
                  scope="Horizontal axial mounting in the current board footprint. Lead forming, hole finish tolerance, standoff and hot clearance require a new package review. No board edit.")
    (MODULE/"runs/r40-package.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result)


if __name__=="__main__":
    main()
