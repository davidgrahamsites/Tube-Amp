"""Split the existing front trace at R17. Keep the rest of T05-D intact."""
from pathlib import Path
from unittest.mock import patch
import json,sys
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'revision-d'))
import board_d as old
from board_d import native,place,before,tracks_t05,paths_t05,nameplate,c
POSE=(41.,35.9,90.)
LABEL=(42.62,35.9)
ORIGINAL=tracks_t05.Copper.path


def path(self,net,width,*pins,layer=native.k.F_Cu):
    if net=='MID_RAW' and pins[0]=='U1.5':
        assert pins==('U1.5',(40.25,32.905),(41,33.655),(41,40.325),'R1.2','R2.1')
        assert width==.27 and layer==native.k.F_Cu
        assert self.point('BIAS5','R17.2')==(41.,34.9)
        assert self.point('MID_RAW','R17.1')==(41.,36.9)
        ORIGINAL(self,'BIAS5',width,*pins[:3],'R17.2')
        ORIGINAL(self,'MID_RAW',width,'R17.1',*pins[3:])
    else:
        ORIGINAL(self,net,width,*pins,layer=layer)


def marks(board):
    old.marks(board)
    part,=[fp for fp in board.GetFootprints() if fp.GetReference()=='R17']
    part.Reference().SetTextAngleDegrees(90)
    layers=set()
    for label in board.GetDrawings():
        if isinstance(label,native.k.PCB_TEXT) and label.GetText().startswith('T05-D'):
            label.SetText('T05-E'+label.GetText()[5:])
            layers.add(label.GetLayer())
    assert layers=={native.k.F_SilkS,native.k.B_SilkS}


def run(folder):
    assert D.parents[2] not in folder.parents and folder.name=='carrier-e'
    assert json.loads((folder/'identity.json').read_text())['revision']=='T05-E'
    refs,_,nets=native.physical(folder)
    assert {k for k,v in refs.items()if v.findtext('footprint')=='T05_Study:R_0603_RESI_PTFR'}=={'R3','R4','R5','R6','R15','R17'}
    assert 'BIAS5'in nets and len(nets)==32
    with patch.dict(before.POS,R17=POSE),patch.dict(before.LABELS,R17=LABEL):
        poses=place.place()
        poses.update({ref:(place.OX+x,place.OY+y,a)for ref,(x,y,a)in before.POS.items()})
        assert len(poses)==len(refs)==62
        with patch.object(place,'place',return_value=poses),patch.dict(c.ACCESS,old.ENTRY), \
             patch.multiple(tracks_t05.Copper,point=c.point,path=path),patch.object(paths_t05,'route',c.route), \
             patch.object(nameplate,'marks',marks),patch.object(native,'TAG','T05-E'):
            native.build(folder)


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve())
