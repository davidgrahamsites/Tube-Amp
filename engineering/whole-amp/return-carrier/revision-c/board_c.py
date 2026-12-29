"""Rebuild T05-C in a staging folder using the B origins and original trace entries."""
from pathlib import Path
import sys
from unittest.mock import patch
import json

D=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(D/"design"),str(D/"placement-b")]
import native,place,paths_t05,tracks_t05,nameplate
import placement_b as before

# Entry points lie 0.175 mm off center within the new pad. Keep prior copper vertices.
ACCESS={"R3.1":(20.575,26.),"R3.2":(22.225,26.),"R4.1":(23.7,28.175),"R4.2":(23.7,29.825),
        "R6.1":(28.,29.175),"R6.2":(28.,30.825),"R15.1":(58.,36.2),"R15.2":(56.35,36.2)}
ORIGINAL_POINT=tracks_t05.Copper.point
ORIGINAL_MARK=nameplate.marks
ORIGINAL_ROUTE=paths_t05.route


def point(self,net,p):
    actual=ORIGINAL_POINT(self,net,p)
    if p not in ACCESS:
        return actual
    x,y=ACCESS[p]
    assert abs(abs(actual[0]-x)+abs(actual[1]-y)-.175)<1.e-6
    return (x,y)


def route(board,lookup,folder):
    ORIGINAL_ROUTE(board,lookup,folder)
    c=tracks_t05.Copper(board,lookup)
    for ref,(x,y) in before.GROUND.items():
        c.path("GND",.32,ref+".2",c.via("GND",x,y,.70,.30))


def marks(board):
    k=native.k
    by={fp.GetReference():fp for fp in board.GetFootprints()}
    unchanged=[p for ref,p in by.items() if ref not in before.POS]
    with patch.object(board,"GetFootprints",return_value=unchanged):
        ORIGINAL_MARK(board)
    for ref,xy in before.LABELS.items():
        name=by[ref].Reference()
        if ref in before.POS:
            name.SetLayer(k.F_SilkS)
            name.SetTextSize(native.mm((.81,.81)))
            name.SetTextThickness(k.FromMM(.135))
            name.SetTextAngleDegrees(0)
            name.SetVisible(True)
        name.SetPosition(tracks_t05.machine(xy))
    layers=set()
    for label in board.GetDrawings():
        if isinstance(label,k.PCB_TEXT) and label.GetText().startswith("T05-A"):
            label.SetText("T05-C"+label.GetText()[5:])
            layers.add(label.GetLayer())
    assert layers=={k.F_SilkS,k.B_SilkS}


def run(folder):
    assert D.parents[2] not in folder.parents and folder.name=="carrier-c"
    assert json.loads((folder/"identity.json").read_text())["revision"]=="T05-C"
    refs,_,_=native.physical(folder)
    assert {k for k,v in refs.items() if v.findtext("footprint")=="T05_Study:R_0603_RESI_PTFR"}=={"R3","R4","R6","R15"}
    poses=place.place()
    poses.update({ref:(place.OX+x,place.OY+y,a) for ref,(x,y,a) in before.POS.items()})
    assert len(poses)==len(refs)==61
    with patch.object(place,"place",return_value=poses),patch.object(tracks_t05.Copper,"point",point), \
         patch.object(paths_t05,"route",route),patch.object(nameplate,"marks",marks),patch.object(native,"TAG","T05-C"):
        native.build(folder)


if __name__=="__main__":
    assert __debug__
    run(Path(sys.argv[1]).resolve())
