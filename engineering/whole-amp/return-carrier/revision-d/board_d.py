"""Use the C trace endpoints for both enlarged R5 pads. Keep C immutable."""
from pathlib import Path
from unittest.mock import patch
import json,sys
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'revision-c'))
import board_c as c
from board_c import native,place,before,tracks_t05,paths_t05,nameplate

ENTRY={'R5.1':(25.075,26.),'R5.2':(26.725,26.)}


def marks(board):
    c.marks(board)
    layers=set()
    for label in board.GetDrawings():
        if isinstance(label,native.k.PCB_TEXT) and label.GetText().startswith('T05-C'):
            label.SetText('T05-D'+label.GetText()[5:])
            layers.add(label.GetLayer())
    assert layers=={native.k.F_SilkS,native.k.B_SilkS}


def run(folder):
    assert D.parents[2] not in folder.parents and folder.name=='carrier-d'
    assert json.loads((folder/'identity.json').read_text())['revision']=='T05-D'
    refs,_,_=native.physical(folder)
    assert {k for k,v in refs.items()if v.findtext('footprint')=='T05_Study:R_0603_RESI_PTFR'}=={'R3','R4','R5','R6','R15'}
    poses=place.place()
    poses.update({ref:(place.OX+x,place.OY+y,a)for ref,(x,y,a)in before.POS.items()})
    assert len(poses)==len(refs)==61
    with patch.object(place,'place',return_value=poses),patch.dict(c.ACCESS,ENTRY), \
         patch.object(tracks_t05.Copper,'point',c.point),patch.object(paths_t05,'route',c.route), \
         patch.object(nameplate,'marks',marks),patch.object(native,'TAG','T05-D'):
        native.build(folder)


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve())
