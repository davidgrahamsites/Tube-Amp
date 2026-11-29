"""Verify ST DPAK numbering, electrode nets, datasheet lands and bridge paths for either rectifier package."""
from pathlib import Path
from copper_paths import track_graph, shortest
import pcbnew as k

REFS=('D201','D202','D203','D204')
LIBRARY=Path(__file__).resolve().parents[1]/'packages/Renegade_Trial.pretty'
# lands_nm lists (pad, length, width). Bridge tracks are at least min_track_nm wide.
PACKAGES={
    # CB-137 to CB-142. Pad 1 is an unused lead, pad 3 is the only anode.
    'Renegade_Trial:ST_STPS5H100B_DPAK':dict(
        value='STPS5H100B-TR',anodes=('3',),min_track_nm=1600000,
        lands_nm=[('1',3000000,1600000),('2',6700000,6700000),('3',3000000,1600000)]),
    # CB-144 trial. Pads 1 and 3 are separate anode leads A1 and A2. Only board copper joins them.
    'Renegade_Trial:ST_STPST10H100SB_DPAK':dict(
        value='STPST10H100SB-TR',anodes=('1','3'),min_track_nm=1400000,
        lands_nm=[('1',2900000,1500000),('2',6500000,6300000),('3',2900000,1500000)]),
}
# Each row contains the cathode and anode, in that order.
ELECTRODES={'D201':('BRIDGE_POS','CTRL_AC1'),'D202':('BRIDGE_POS','CTRL_AC2'),
            'D203':('CTRL_AC1','BRIDGE_NEG'),'D204':('CTRL_AC2','BRIDGE_NEG')}
# Before CB-139 the bridge outputs shared the on-board reservoir nets.
LEGACY_NETS={'BRIDGE_POS':'CTRL_RAW','BRIDGE_NEG':'NEG_RAW'}
LEGACY_ELECTRODES={ref:tuple(LEGACY_NETS.get(net,net) for net in pair) for ref,pair in ELECTRODES.items()}
PATHS=[('D201.2','D202.2'),('D203.3','D204.3'),('JC008.1','D201.3'),
       ('JC008.1','D203.2'),('JC009.1','D202.3'),('JC009.1','D204.2')]


def copper_pads(footprint):
    """Numbered front-copper pads. Paste-only apertures carry no number and are skipped."""
    return {p.GetNumber():p for p in footprint.Pads() if p.IsOnLayer(k.F_Cu)}


def electrodes(board):
    """Return the electrode map that matches this board, current or pre-CB-139."""
    tab=copper_pads(board.FindFootprintByReference('D201'))['2']
    return LEGACY_ELECTRODES if tab.GetNetname()=='CTRL_RAW' else ELECTRODES


def package(board):
    """Return the library name and data of the one rectifier package used by all four positions."""
    names={board.FindFootprintByReference(ref).GetFPIDAsString() for ref in REFS}
    assert len(names)==1,names
    name=names.pop()
    return name,PACKAGES[name]


def bridge_tracks(board):
    """Routed bridge segments, without vias."""
    _,part=package(board)
    nets={net for pair in electrodes(board).values() for net in pair}
    return [t for t in board.GetTracks() if not isinstance(t,k.PCB_VIA) and t.GetNetname() in nets
            and t.GetWidth()>=part['min_track_nm']]


def lands(board):
    """Package, value, electrode nets and datasheet lands of all four rectifiers. Independent of the routes."""
    wanted=electrodes(board)
    name,part=package(board)
    sample=k.FootprintLoad(str(LIBRARY),name.split(':')[1])
    lands=sorted((n,p.GetSize().x,p.GetSize().y) for n,p in copper_pads(sample).items())
    assert lands==part['lands_nm'],lands
    for ref in REFS:
        f=board.FindFootprintByReference(ref)
        assert f.GetValue()==part['value'] and f.GetLayer()==k.F_Cu,ref
        pads=copper_pads(f)
        cathode,anode=wanted[ref]
        nets={'1':'','2':cathode,'3':anode}
        nets.update({n:anode for n in part['anodes']})
        assert {n:p.GetNetname() for n,p in pads.items()}==nets,ref
        for n,a in pads.items():
            b=sample.FindPadByNumber(n)
            assert a.GetFPRelativePosition()==b.GetFPRelativePosition() and a.GetSize()==b.GetSize()
    return name


def verify(board):
    """Lands, then the CB-137 to CB-144 route rules: winding pads JC008 and JC009, back layer only on BRIDGE_NEG.

    A board with the keyed entry JC021 has other routes. check_layout.py calls lands() and check_keyed_entry there."""
    lands(board)
    tracks=bridge_tracks(board)
    # Only the negative output may use the back layer.
    assert tracks and all(t.GetLayer()==k.F_Cu or t.GetNetname()=='BRIDGE_NEG' for t in tracks)
    pads,network=track_graph(board,tracks)
    return {a+' to '+b:shortest(pads,network,tuple(a.split('.')),tuple(b.split('.'))) for a,b in PATHS}
