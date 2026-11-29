"""Read the reset, clock, bypass and regulator copper from the native Power and Control board."""
import math
import pcbnew as k

from check_keyed_entry import fab_box, gap
from check_bank_interface import pad_box, resistance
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


# New paths that the trial board must retain on each subsequent placement.
FEED_AND_SWITCH = {
    'U5_FILTERED_IN': ('U5.1', 'C205.1', 'R804.2'),
    'CH_Q': ('U2.5', 'R331.1'),
    'CH_GATE': ('R331.2', 'R332.1'),
    'REV_GATE': ('R341.2', 'R342.1'),
    'DB_CH': ('R303.2', 'R304.1', 'C301.1'),
    'DB_REV': ('R313.2', 'C311.1'),
}


# Drain and local flyback diode share the coil net with the outbound harness pin.
# The source return joins the regulator ground; check the long return separately below.
DRIVER_GROUPS = {
    'CH_Q': ('U2.5', 'R331.1'),
    'REV_Q': ('U2.9', 'R341.1'),
    'CH_GATE': ('Q1.1', 'R331.2', 'R332.1'),
    'REV_GATE': ('Q2.1', 'R341.2', 'R342.1'),
    'COIL_CH': ('Q1.3', 'D333.2', 'JC006.1'),
    'COIL_REV': ('Q2.3', 'D342.2', 'JC007.1'),
    'GND': ('Q1.2', 'Q2.2', 'R332.2', 'R342.2', 'JC010.1'),
}


# The jack and panel buttons have separate inputs. The series cable
# resistors join their paths before the clamp pair and debounce filter.
SWITCH_INPUTS = {
    'PEDAL_CH': ('JC012.1', 'R301.1'),
    'PEDAL_REV': ('JC013.1', 'R311.1'),
    'BTN_CH': ('JC004.1', 'R301.2', 'R302.2', 'D301.2', 'D302.1', 'R303.1'),
    'BTN_REV': ('JC005.1', 'R311.2', 'R312.2', 'D311.2', 'D312.1', 'R313.1'),
    '+5V': ('U5.3', 'R302.1', 'R312.1', 'D301.1', 'D311.1', 'D206.2'),
    'GND': ('JC010.1', 'D302.2', 'D312.2', 'C301.2', 'C311.2', 'U1.7'),
}


# Original one-pin solder points and their two-pin keyed replacements.
# The first pin remains the switch signal. The second pin is its own wired return.
SWITCH_PORTS = {
    'PEDAL_CH': ('JC012', 'JC023'),
    'BTN_CH': ('JC004', 'JC024'),
    'PEDAL_REV': ('JC013', 'JC025'),
    'BTN_REV': ('JC005', 'JC026'),
}


def keyed_switch_inputs(footprints):
    installed = {new for old, new in SWITCH_PORTS.values() if new in footprints}
    if not installed:
        return False
    assert installed == {new for old, new in SWITCH_PORTS.values()}
    assert not any(old in footprints for old, new in SWITCH_PORTS.values())
    return True


def switch_inputs(footprints):
    if not keyed_switch_inputs(footprints):
        return SWITCH_INPUTS
    groups = dict(SWITCH_INPUTS)
    for net, (old, new) in SWITCH_PORTS.items():
        original, *recipients = groups[net]
        assert original == old + '.1'
        groups[net] = (new + '.1', *recipients)
    groups['GND'] += tuple(new + '.2' for old, new in SWITCH_PORTS.values())
    return groups


def measure_groups(edges, groups, footprints):
    lengths = {}
    for net, names in groups.items():
        first, *rest = (tuple(name.split('.')) for name in names)
        for ref, pin in [first, *rest]:
            assert footprints[ref].FindPadByNumber(pin).GetNetname() == net, (ref, pin)
        lengths[net] = {'.'.join(end): route_length(edges, ('pin', *first), ('pin', *end))
                        for end in rest}
        assert all(length is not None and length > 0 for length in lengths[net].values()), (net, lengths[net])
    return lengths


def coil_supply(board, edges, footprints):
    groups = {
        '+12V': ('JC001.1', 'D333.1', 'D342.1', 'D205.2', 'R803.1', 'C203.1', 'C204.1', 'D206.1'),
        'GND': ('U5.2', 'Q1.2', 'Q2.2', 'JC010.1', 'C203.2', 'C204.2'),
        'DB_REV': ('C311.1', 'R313.2', 'R314.1'),
        'DB_CH': ('C301.1', 'R303.2', 'R304.1'),
    }
    paths = measure_groups(edges, groups, footprints)
    ohms = [(a, b, r) for a, b, _, r in edges if a != b and r > 0]
    rows = []
    # Two 18 mA coils on each driver. Bound the shared return with both drivers on.
    for start, end, current_A in (
        ('JC001.1', 'D333.1', .036), ('JC001.1', 'D342.1', .036),
        ('JC001.1', 'R803.1', .1595), ('Q1.2', 'U5.2', .072), ('Q2.2', 'U5.2', .072),
    ):
        u, v = ('pin', *start.split('.')), ('pin', *end.split('.'))
        cold = resistance(ohms, u, v)
        hot = cold * (1 + .00393 * (85 - 20))
        rows.append(dict(start=start, end=end, current_A=current_A,
                         copper_mohm_20C=round(cold * 1000, 3),
                         copper_drop_mV_85C=round(hot * current_A * 1000, 3)))
    plus_pads = sorted(pad.GetParentFootprint().GetReference()+'.'+pad.GetNumber()
                       for pad in board.GetPads() if pad.GetNetname()=='+12V')
    port = ('pin', 'JC001', '1')
    # Keep an inventory of the original 12 V regulator parts as U4 placement evolves.
    return dict(paths_mm=paths, copper_at_load=rows, copper_um=70, barrel_plating_um=25,
                positive_pads_outside_landing_copper=[pad for pad in plus_pads if
                    route_length(edges, port, ('pin', *pad.split('.'))) is None])


def pullup_fit(board, fps):
    # Cylindrical bodies parallel to the board. Axial overlap gives a conservative
    # transverse gap if lead forming shifts a resistor along its axis.
    def centre_y(ref):
        a, b = [fps[ref].FindPadByNumber(pin).GetPosition() for pin in ('1','2')]
        assert a.y == b.y, ref
        return a.y / 1e6
    assert fps['R804'].GetLayer()==k.F_Cu and fps['R804'].GetValue()=='9.1R AC05'
    radius_hot, radius_pullup = 7.5 / 2, 2.6 / 2
    thickness=board.GetDesignSettings().GetBoardThickness()/1e6
    rows={}
    for ref in ('R321','R322'):
        fp=fps[ref]
        assert fp.IsFlipped() and fp.GetFieldText('Selected_MPN')=='MF0207FTE52-10K'
        assert all(p.IsOnLayer(k.F_Cu) and p.IsOnLayer(k.B_Cu) and p.GetDrillSize().x>0 for p in fp.Pads())
        dy=abs(centre_y(ref)-centre_y('R804'))
        radii=radius_hot+radius_pullup
        gap_mm=math.hypot(dy,thickness+radii)-radii
        drift_mm=math.hypot(max(0,dy-1),thickness+radii)-radii
        assert drift_mm>3, (ref,drift_mm)
        x=sum(fp.FindPadByNumber(pin).GetPosition().x for pin in ('1','2'))/2e6
        y=centre_y(ref)
        # Include 0.5 mm assembly drift around the maximum 6.8 x 2.6 mm MF0207 body.
        reserve=[x-3.9,y-1.8,x+3.9,y+1.8]
        adjacent=min((gap(reserve,pad_box(p)),p.GetParentFootprint().GetReference(),p.GetNumber())
                     for p in board.GetPads() if p.HasHole() and p.GetParentFootprint().GetReference()!=ref)
        assert adjacent[0]>0, (ref, adjacent)
        rows[ref]=dict(reserved_xy_mm=reserve,closest_foreign_drilled_pad_mm=adjacent,axis_spacing_y_mm=dy,centred_cylinders_gap_mm=round(gap_mm,3),
                       opposed_half_mm_offsets_gap_mm=round(drift_mm,3))
    return dict(board_thickness_mm=thickness,rear_pullups=rows,
                assumed_max_body_lift_mm=0.5,required_free_rear_depth_for_body_mm=3.1,
                actual_tray_depth_verified=False)


def verify(board):
    fps = {f.GetReference():f for f in board.GetFootprints()}
    tracks = list(board.GetTracks())
    extension = any(t.GetNetname()=='CH_Q' for t in tracks)
    groups = {**GROUPS, **FEED_AND_SWITCH} if extension else GROUPS
    edges = joined_copper(board, set(groups) | set(DRIVER_GROUPS) | set(SWITCH_INPUTS) | {'+12V'}, .070, 25)
    lengths = measure_groups(edges, groups, fps)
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
    result = dict(paths_mm=lengths, R804_fabrication_outline_gap_mm=distances,
                disconnected_clock_control='U1.2 to U2.3', published_temperature_measurements=False)
    if any(t.GetNetname() in ('COIL_CH', 'COIL_REV') for t in tracks):
        result['coil_driver_paths_mm'] = measure_groups(edges, DRIVER_GROUPS, fps)
        for ref in ('Q1','Q2'):
            assert fps[ref].GetValue() == 'AO3400A' and fps[ref].GetLayer() == k.F_Cu
        neighbors = {'Q1': ('D333','Q2','D205','D207'), 'Q2': ('D205','Q1','D207','D333')}
        driver_gaps = {ref: {other: round(gap(fab_box(fps[ref]), fab_box(fps[other])),3)
                             for other in others} for ref, others in neighbors.items()}
        assert all(distance > 0 for gaps in driver_gaps.values() for distance in gaps.values())
        result['driver_body_gaps_mm'] = driver_gaps
        result['coil_supply'] = coil_supply(board, edges, fps)
    if any(t.GetNetname() in ('PEDAL_CH','PEDAL_REV') for t in tracks):
        result['switch_input_paths_mm'] = measure_groups(edges, switch_inputs(fps), fps)
        # Record the capacitor-to-gate resistor and the separate return to U1's physical ground pin.
        switch_legs = {}
        for channel, cap, resistor in [('CH','C301','R304'),('REV','C311','R314')]:
            signal = measure_groups(edges, {'DB_'+channel:(cap+'.1',resistor+'.1')}, fps)
            ground = measure_groups(edges, {'GND':(cap+'.2','U1.7')}, fps)
            switch_legs[channel] = {'signal_mm':signal['DB_'+channel][resistor+'.1'],
                                    'return_mm':ground['GND']['U1.7']}
        result['switch_filter_legs'] = switch_legs
    if extension:
        result['feed_and_switch_paths_verified']=True
    if fps['R321'].IsFlipped() or fps['R322'].IsFlipped():
        result['underside_assembly']=pullup_fit(board,fps)
    return result
