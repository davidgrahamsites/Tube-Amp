"""T05-B. Add two local shunts to a staged T05_Return board using the A factories."""
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
CARRIER=HERE.parent
POS={'R15':(57.175,36.20,180),'R16':(59.65,24.85,0)}
LABELS={'R15':(57.175,38.30),'R16':(62.22,25.11),'U2':(63.75,23.70)}
GROUND={'R15':(55.05,36.20),'R16':(60.475,23.62)}
NETS={'R15':'MUTE','R16':'MODE_BD'}


def build(folder):
    """Accept the ordinary native.build inputs in a staging directory outside the project."""
    import native,place,nameplate,paths_t05,tracks_t05
    k=native.k
    folder=Path(folder).resolve()
    if CARRIER.parents[2] in (folder,*folder.parents):
        raise ValueError('Use a separate T05-B staging directory outside the project.')
    refs,pins,names=native.physical(folder)
    assert len(refs)==61 and refs['R13'].findtext('value')=='22k'
    for ref,net in NETS.items():
        assert refs[ref].findtext('footprint')=='Resistor_SMD:R_0603_1608Metric'
        assert pins[ref]['1'][0]==names[net] and pins[ref]['2'][0]==names['GND']
    poses=place.place()
    assert set(poses)==set(refs)-set(POS)
    poses.update({r:(place.OX+x,place.OY+y,a)for r,(x,y,a)in POS.items()})
    route_a=paths_t05.route
    mark_a=nameplate.marks

    def route(board,lookup,work):
        route_a(board,lookup,work)
        c=tracks_t05.Copper(board,lookup)
        for ref,(x,y) in GROUND.items():
            c.path('GND',.32,ref+'.2',c.via('GND',x,y,.70,.30))

    def marks(board):
        fps={fp.GetReference():fp for fp in board.GetFootprints()}
        # The A label factory consumes exactly its 59 reference names.
        keep=[fp for ref,fp in fps.items()if ref not in POS]
        with patch.object(board,'GetFootprints',return_value=keep):
            mark_a(board)
        assert len(board.GetFootprints())==61
        for ref,xy in LABELS.items():
            label=fps[ref].Reference()
            if ref in POS:
                label.SetLayer(k.F_SilkS)
                label.SetTextSize(native.mm((.81,.81)))
                label.SetTextThickness(k.FromMM(.135))
                label.SetTextAngleDegrees(0)
                label.SetVisible(True)
            label.SetPosition(tracks_t05.machine(xy))
        sides=set()
        for text in board.GetDrawings():
            if isinstance(text,k.PCB_TEXT) and text.GetText().startswith('T05-A'):
                text.SetText('T05-B'+text.GetText()[5:])
                sides.add(text.GetLayer())
        assert sides=={k.F_SilkS,k.B_SilkS}

    with patch.object(place,'place',return_value=poses),patch.object(paths_t05,'route',route),\
         patch.object(nameplate,'marks',marks),patch.object(native,'TAG','T05-B'):
        native.build(folder)


if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:raise SystemExit('Use KiCad Python placement_b.py STAGE')
    sys.path.insert(0,str(CARRIER/'design'))
    build(sys.argv[1])
