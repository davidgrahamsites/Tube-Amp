"""Read the reset, clock, bypass and regulator copper from the native Power and Control board."""
import pcbnew as k

from check_keyed_entry import fab_box, gap
from copper_path import joined_copper, route_length

# Each group starts at a named schematic pin. All following pins must be reachable on the same net.
GROUPS = {
    'RESET_RAW_N': ('U3.1', 'R321.2', 'U1.5'),
    'RESET_CT': ('U3.4', 'C321.1'),
    'MR_N': ('U3.3', 'R322.2', 'JC011.1'),
    'RESET_INV': ('U1.6', 'U1.9'),
    'RESET_N': ('U1.8', 'U2.1', 'U2.13'),
    'CLK_CH': ('U1.2', 'U2.3'),
    'CLK_REV': ('U1.4', 'U2.11'),
    'CH_QN': ('U2.2', 'U2.6'),
    'REV_QN': ('U2.8', 'U2.12'),
    'DB_CH_INPUT': ('U1.1', 'R304.2'),
    'DB_REV_INPUT': ('U1.3', 'R314.2'),
    'U5_FILTERED_IN': ('U5.1', 'C205.1'),
    '+5V': ('U5.3', 'C206.1', 'U1.14', 'U2.14', 'U2.4', 'U2.10', 'U3.5', 'U3.6',
            'R321.1', 'R322.1', 'C351.1', 'C352.1', 'C353.1'),
    'GND': ('U5.2', 'C205.2', 'C206.2', 'C210.2', 'C321.2', 'C351.2', 'C352.2',
            'C353.2', 'U1.7', 'U1.11', 'U1.13', 'U2.7', 'U3.2'),
}


def verify(board):
    fps = {f.GetReference():f for f in board.GetFootprints()}
    tracks = list(board.GetTracks())
    edges = joined_copper(board, set(GROUPS), .070, 25)
    lengths = {}
    for net, names in GROUPS.items():
        first, *rest = (tuple(name.split('.')) for name in names)
        for ref, pin in [first, *rest]:
            assert fps[ref].FindPadByNumber(pin).GetNetname()==net, (ref,pin)
        lengths[net] = {'.'.join(end):route_length(edges,('pin',*first),('pin',*end)) for end in rest}
        assert all(length is not None and length > 0 for length in lengths[net].values()), (net, lengths[net])
    # Cut the clock at its driver. A graph that joins nodes by net name alone would miss this fault.
    pin = fps['U1'].FindPadByNumber('2')
    cuts = [t for t in tracks if t.GetNetname()=='CLK_CH' and pin.GetPosition() in (t.GetStart(),t.GetEnd())]
    assert len(cuts)==1
    board.Remove(cuts[0])
    try:
        cut_edges = joined_copper(board, {'CLK_CH'}, .070, 25)
        assert route_length(cut_edges, ('pin','U1','2'), ('pin','U2','3')) is None
    finally:
        board.Add(cuts[0])
    hot = fab_box(fps['R804'])
    distances = {r:round(gap(hot,fab_box(fps[r])),3) for r in
                 ('R321','R322','U1','U2','U3','C321','C351','C352','C353','C210')}
    assert min(distances.values())>0
    return dict(paths_mm=lengths, R804_fabrication_outline_gap_mm=distances,
                disconnected_clock_control='U1.2 to U2.3', published_temperature_measurements=False)
