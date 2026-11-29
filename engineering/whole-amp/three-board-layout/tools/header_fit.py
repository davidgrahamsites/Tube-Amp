"""Transform the Reverb headers into tray coordinates and screen the plug approach."""
from math import isclose

import pcbnew as k


def board_box(footprint):
    box = footprint.GetBoundingBox(False, False)
    return [value / 1e6 for value in (box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom())]


def header_fit(plan, reverb, main):
    face = plan['reverb']['face_x']
    wall = plan['wall']
    ox, oy = plan['horizontal_board_origins']['Main']
    front = plan['reverb']['front_y']
    height = reverb.GetBoardEdgesBoundingBox().GetHeight() / 1e6
    # Use mounting-hole centres as datums. Edge.Cuts line width changes its drawing box.
    mounting = {f.GetReference(): f.GetPosition() for f in reverb.GetFootprints()}
    assert isclose(height, 72, abs_tol=.06)
    top = plan['reverb']['bottom_z'] + 72
    assert tuple(mounting['H1']) == (5000000, 5000000)
    assert tuple(mounting['H3']) == (95000000, 67000000)
    results = {}
    for ref, header, plug, positions in [('JR1','1766770','1766990',2), ('JR5','1766783','1767012',3)]:
        fp = reverb.FindFootprintByReference(ref)
        assert fp.GetValue() == header and fp.GetLayer() == k.F_Cu
        pads = sorted(fp.Pads(), key=lambda pad: pad.GetNumber())
        assert len(pads) == positions
        tray_pins = [(front + pad.GetPosition().x / 1e6, top - pad.GetPosition().y / 1e6) for pad in pads]
        assert all(isclose(a[0], b[0]) or isclose(a[1], b[1]) for a,b in zip(tray_pins, tray_pins[1:]))
        assert all(isclose(abs(a[0]-b[0]) + abs(a[1]-b[1]), 7.62) for a,b in zip(tray_pins, tray_pins[1:]))
        row_axis = 0 if isclose(tray_pins[0][1], tray_pins[-1][1]) else 1
        # The plug is 2.81 mm wider than each end of its pin row. On the other
        # axis, bound possible registration by the header plus the entire plug height.
        other_axis = 1 - row_axis
        pin_row = [pin[row_axis] for pin in tray_pins]
        bands = [None, None]
        bands[row_axis] = [min(pin_row)-2.81, max(pin_row)+2.81]
        body = board_box(fp)
        header_band = ([front+body[0], front+body[2]] if other_axis == 0
                       else [top-body[3], top-body[1]])
        bands[other_axis] = [header_band[0]-15, header_band[1]+15]
        xmax = face + 12 + 18.2
        ymax, ymin = bands[0][1], bands[0][0]
        possible = []
        for part in main.GetFootprints():
            x0,y0,x1,y1 = board_box(part)
            if x0+ox <= xmax and x1+ox >= face and y0+oy <= ymax and y1+oy >= ymin:
                possible.append(part.GetReference())
        results[ref] = dict(header=header, plug=plug, pin_centres_yz_mm=[[round(n,3) for n in pin] for pin in tray_pins],
                            approach_yz_mm=[[round(n,3) for n in band] for band in bands],
                            overlap_with_Main_edge_x_mm=round(xmax-ox,3),
                            floor_gap_lower_bound_mm=round(bands[1][0]-wall,3),
                            approach_box_crosses_floor=bands[1][0] < wall,
                            Main_footprints_in_xy_projection=sorted(possible))
    tail = face-wall-3.9
    assert tail >= 5.5, 'Revisit the nominal bare terminal tail-to-wall spacing'
    return dict(bare_tail_to_wall_mm=round(tail,3), bare_header_to_Main_edge_mm=round(ox-face-12,3),
                plug_exterior_x_limit_at_socket_mouth_mm=round(xmax,3), headers=results,
                installed_and_service_clearance_verified=False)
