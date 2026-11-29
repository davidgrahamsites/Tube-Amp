"""Verify ST DPAK numbering, electrode nets, Figure 10 lands and bridge paths."""
from pathlib import Path
from copper_paths import track_graph, shortest
import pcbnew as k

REFS=('D201','D202','D203','D204')
PACKAGE='Renegade_Trial:ST_STPS5H100B_DPAK'
# Each row contains the cathode and anode, in that order.
ELECTRODES={'D201':('BRIDGE_POS','CTRL_AC1'),'D202':('BRIDGE_POS','CTRL_AC2'),
            'D203':('CTRL_AC1','BRIDGE_NEG'),'D204':('CTRL_AC2','BRIDGE_NEG')}
# Before CB-139 the bridge outputs shared the on-board reservoir nets.
LEGACY_NETS={'BRIDGE_POS':'CTRL_RAW','BRIDGE_NEG':'NEG_RAW'}
LEGACY_ELECTRODES={ref:tuple(LEGACY_NETS.get(net,net) for net in pair) for ref,pair in ELECTRODES.items()}

def electrodes(board):
    """Return the electrode map that matches this board, current or pre-CB-139."""
    tab=[p for p in board.FindFootprintByReference('D201').Pads() if p.GetNumber()=='2' and p.IsOnLayer(k.F_Cu)][0]
    return LEGACY_ELECTRODES if tab.GetNetname()=='CTRL_RAW' else ELECTRODES
PATHS=[('D201.2','D202.2'),('D203.3','D204.3'),('JC008.1','D201.3'),
       ('JC008.1','D203.2'),('JC009.1','D202.3'),('JC009.1','D204.2')]

def verify(board):
    wanted=electrodes(board)
    library=Path(__file__).resolve().parents[1]/'packages/Renegade_Trial.pretty'
    sample=k.FootprintLoad(str(library),'ST_STPS5H100B_DPAK')
    expected=sorted((p.GetNumber(),p.GetSize().x,p.GetSize().y) for p in sample.Pads() if p.IsOnLayer(k.F_Cu))
    assert expected==[('1',3000000,1600000),('2',6700000,6700000),('3',3000000,1600000)]
    for ref in REFS:
        f=board.FindFootprintByReference(ref)
        assert (f.GetValue(),f.GetFPIDAsString())==('STPS5H100B-TR',PACKAGE)
        pads={p.GetNumber():p for p in f.Pads() if p.IsOnLayer(k.F_Cu)}
        assert set(pads)=={'1','2','3'} and pads['1'].GetNetname()==''
        assert (pads['2'].GetNetname(),pads['3'].GetNetname())==wanted[ref]
        assert f.GetLayer()==k.F_Cu
        for i,a in pads.items():
            b=sample.FindPadByNumber(i)
            assert a.GetFPRelativePosition()==b.GetFPRelativePosition() and a.GetSize()==b.GetSize()
    bridge_nets={net for pair in wanted.values() for net in pair}
    tracks=[t for t in board.GetTracks() if not isinstance(t,k.PCB_VIA) and t.GetNetname() in bridge_nets
            and t.GetWidth()>=1600000]
    # Only the CB-139 negative output may use the back layer.
    assert tracks and all(t.GetLayer()==k.F_Cu or t.GetNetname()=='BRIDGE_NEG' for t in tracks)
    pads,network=track_graph(board,tracks)
    return {a+' to '+b:shortest(pads,network,tuple(a.split('.')),tuple(b.split('.'))) for a,b in PATHS}
