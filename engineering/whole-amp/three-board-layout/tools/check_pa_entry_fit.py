"""Screen the PA screw terminal against the current Main PCB on a half-millimetre grid."""
import hashlib
import json
import math
from pathlib import Path

import pcbnew as k

from check_layout import BOARDS, MODULE

PACKAGE = 'Phoenix_1714971_MKDS5_2_P9.52'
RAIL = 'PA340_RAIL'
RETURN = 'PA_LOCAL_RETURN'
STEP = 0.5


def box(rect):
    return tuple(k.ToMM(v) for v in (rect.GetLeft(), rect.GetTop(), rect.GetRight(), rect.GetBottom()))


def allowed(sites, moving, fixed, clearance):
    """Eliminate origins giving less than the specified edge-to-edge box distance."""
    x0, y0, x1, y1 = moving
    a, b, c, d = fixed
    left, right = a-x1, c-x0
    top, bottom = b-y1, d-y0
    margin = clearance**2
    return [(x,y) for x,y in sites if x < left-clearance or x > right+clearance
            or y < top-clearance or y > bottom+clearance
            or max(left-x, x-right, 0)**2 + max(top-y, y-bottom, 0)**2 > margin]


def rotate(point, angle):
    x,y = point
    return ((x,y),(y,-x),(-x,-y),(-y,x))[angle//90]


def screen(board_path, *, omit=()):
    board = k.LoadBoard(str(board_path))
    lib = MODULE/'packages/Renegade_Trial.pretty'
    fp = k.FootprintLoad(str(lib), PACKAGE)
    assert fp and len(list(fp.Pads())) == 2
    pads = {p.GetNumber():p for p in fp.Pads()}
    assert pads['1'].GetPosition() == k.VECTOR2I(0,0)
    assert pads['2'].GetPosition() == k.VECTOR2I(9520000,0)
    assert pads['1'].GetShape()==k.PAD_SHAPE_RECT and pads['2'].GetShape()==k.PAD_SHAPE_CIRCLE
    assert all(p.GetDrillSize()==k.VECTOR2I(1300000,1300000) and p.GetSize()==k.VECTOR2I(3000000,3000000) for p in pads.values())
    body, = (i for i in fp.GraphicalItems() if i.GetLayer()==k.F_Fab)
    assert body.GetStart()==k.VECTOR2I(-4760000,-4600000) and body.GetEnd()==k.VECTOR2I(14280000,7900000)
    reserve = json.loads((MODULE/'chassis.json').read_text())['main_support_reserves']
    corners = k.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(corners, False)
    assert corners.OutlineCount()==1
    front = []
    rear = []
    for part in board.GetFootprints():
        if part.GetReference() in ('JM904', *omit):
            continue
        layer = k.B_CrtYd if part.IsFlipped() else k.F_CrtYd
        court = part.GetCourtyard(layer)
        bounds = box(court.BBox() if court.OutlineCount() else part.GetBoundingBox(False,False))
        (rear if part.IsFlipped() else front).append(bounds)
    protected = [(x-reserve['radius_mm'],y-reserve['radius_mm'],x+reserve['radius_mm'],y+reserve['radius_mm'])
                 for x,y in reserve['centres']]
    copper = [(item.GetNetname(), box(item.GetBoundingBox())) for item in
              [*board.GetPads(),*board.GetTracks(),*(s for s in board.GetDrawings() if s.GetLayer() in (k.F_Cu,k.B_Cu))]
              if not (isinstance(item,k.PAD) and item.GetParentFootprint().GetReference() in ('JM904', *omit))]
    front += [box(p.GetBoundingBox()) for p in board.GetPads() if p.IsOnLayer(k.F_Cu) and p.GetParentFootprint().GetReference() not in ('JM904', *omit)]
    bounds = board.GetBoardEdgesBoundingBox()
    grid = [(ix*STEP,iy*STEP) for ix in range(math.floor(k.ToMM(bounds.GetLeft())/STEP),math.ceil(k.ToMM(bounds.GetRight())/STEP))
            for iy in range(math.floor(k.ToMM(bounds.GetTop())/STEP),math.ceil(k.ToMM(bounds.GetBottom())/STEP))]
    obstacles = front + protected
    rows = []
    for angle in (0,90,180,270):
        fp.SetOrientationDegrees(angle)
        cb = box(fp.GetCourtyard(k.F_CrtYd).BBox())
        sites = grid
        for obstacle in obstacles:
            sites = allowed(sites,cb,obstacle,0)
        sites = [(x,y) for x,y in sites if all(corners.Contains(k.VECTOR2I(k.FromMM(x+dx), k.FromMM(y+dy)))
                 for dx in (cb[0]-.5,cb[2]+.5) for dy in (cb[1]-.5,cb[3]+.5))]
        body_count = len(sites)
        for number,net in [('1',RAIL),('2',RETURN)]:
            bounds = box(pads[number].GetBoundingBox())
            for obstacle in rear:
                sites = allowed(sites,bounds,obstacle,.2)
            for obstacle in protected:
                sites = allowed(sites,bounds,obstacle,5.5 if net==RAIL else .25)
            for other,obstacle in copper:
                if other!=net:
                    # Reserve 5.5 mm to all foreign copper for either terminal as a conservative routing trial.
                    sites = allowed(sites,bounds,obstacle,5.5)
        electrical = len(sites)
        pts = [rotate((x,y),angle) for x in (-4.76,14.28) for y in (7.9,17.9)]
        wire_box = (min(x for x,y in pts),min(y for x,y in pts),max(x for x,y in pts),max(y for x,y in pts))
        for obstacle in obstacles:
            sites = allowed(sites,wire_box,obstacle,0)
        rows.append(dict(rotation_deg=angle,body_sites=body_count,after_pad_screen=electrical,
                         after_wire_access=len(sites),sample_pin1_xy_mm=sites[:3]))
    return dict(board_sha256=hashlib.sha256(board_path.read_bytes()).hexdigest(),grid_mm=STEP,
                footprint=PACKAGE, terminal_gap_mm=9.52-3, sharp_pin_nominal_drill_margin_mm=1.3-.9*math.sqrt(2),
                trials=rows, limits='Top-side placement, cardinal rotations, conservative bounding rectangles, '
                '5.5 mm for either pin to foreign copper, 10 mm straight wire entry. No cabinet, tool or bent-wire proof.')


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board', type=Path, default=BOARDS/'Renegade_Main.kicad_pcb')
    parser.add_argument('--output', type=Path, default=MODULE/'review/pa-entry-fit.json')
    args = parser.parse_args()
    result = screen(args.board)
    # Omit one storage capacitor on an analysis copy as a positive control for the search geometry.
    control = screen(args.board, omit=('C801',))
    assert any(row['body_sites'] for row in control['trials'])
    result['control_without_C801'] = control['trials']
    args.output.write_text(json.dumps(result,indent=2)+'\n')
