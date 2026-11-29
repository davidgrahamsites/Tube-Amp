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


def main_xh_fit(main):
    """Screen the two top-entry XH bodies against adjacent component courtyards."""
    results={}
    for ref,count in [('JM902',5),('JM903',3)]:
        fp=main.FindFootprintByReference(ref)
        first=fp.FindPadByNumber('1').GetPosition()
        last=fp.FindPadByNumber(str(count)).GetPosition()
        pitch_span=2.5*(count-1)
        ux,uy=(last.x-first.x)/(pitch_span*1e6),(last.y-first.y)/(pitch_span*1e6)
        assert isclose(abs(ux)+abs(uy),1) and (ux==0 or uy==0)
        origin=(first.x/1e6,first.y/1e6)
        corners=[(origin[0]+ux*x-uy*y,origin[1]+uy*x+ux*y)
                 for x in (-2.45,pitch_span+2.45) for y in (-2.35,3.40)]
        xa,ya=map(min,zip(*corners));xb,yb=map(max,zip(*corners))
        fab=next(s for s in fp.GraphicalItems() if isinstance(s,k.PCB_SHAPE) and s.GetLayer()==k.F_Fab and s.GetShape()==k.SHAPE_T_RECT)
        actual=fab.GetBoundingBox()
        assert max(abs(a-c/1e6) for a,c in zip((xa,ya,xb,yb),(actual.GetLeft(),actual.GetTop(),actual.GetRight(),actual.GetBottom())))<.06
        gaps=[]
        beneath=[]
        for other in main.GetFootprints():
            if other.GetReference()==ref:continue
            courtyard=other.GetCourtyard(k.B_CrtYd if other.IsFlipped() else k.F_CrtYd)
            box=courtyard.BBox() if courtyard.OutlineCount() else other.GetBoundingBox(False,False)
            dx=max(0,box.GetLeft()/1e6-xb,xa-box.GetRight()/1e6)
            dy=max(0,box.GetTop()/1e6-yb,ya-box.GetBottom()/1e6)
            if other.IsFlipped():
                # An underside part cannot meet the plug. It is listed when it lies below the housing.
                if not (dx or dy):beneath.append(other.GetReference())
                continue
            gaps.append(((dx*dx+dy*dy)**.5,other.GetReference()))
        gap,nearest=min(gaps)
        assert gap>0,(ref,nearest)
        results[ref]=dict(housing='XHP-'+str(count),header_box_xy_mm=[xa,ya,xb,yb],catalog_mated_height_mm=9.8,
                          nearest_other_envelope=nearest,nominal_side_gap_mm=round(gap,3),underside_parts_below=sorted(beneath),
                          withdrawal_and_lead_bend_verified=False)
    return results
