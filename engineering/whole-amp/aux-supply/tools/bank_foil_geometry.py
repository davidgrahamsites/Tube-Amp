"""Export two-layer rectifier copper polygons and holes for the sheet-resistance solver."""
import hashlib
import json
from pathlib import Path
import sys

import pcbnew as k

NETS = ('CTRL_AC1', 'CTRL_AC2', 'BRIDGE_POS', 'BRIDGE_NEG', 'CTRL_RAW', 'NEG_RAW', 'GND')


def positions(outline):
    return [[outline.CPoint(i).x / 1e6, outline.CPoint(i).y / 1e6] for i in range(outline.PointCount())]


def extract(path):
    board = k.LoadBoard(str(path))
    assert board.GetCopperLayerCount() == 2 and board.GetAreaCount() == 0
    nets = {net: dict(lands=[], traces=[], holes=[]) for net in NETS}
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            net = nets.get(pad.GetNetname())
            if net is None:
                continue
            if not pad.IsOnLayer(k.F_Cu) and not pad.IsOnLayer(k.B_Cu):
                continue
            ref = footprint.GetReference()+'.'+pad.GetNumber()
            point = [pad.GetPosition().x/1e6, pad.GetPosition().y/1e6]
            for layer in (k.F_Cu, k.B_Cu):
                if pad.IsOnLayer(layer):
                    shape = pad.GetEffectivePolygon(layer)
                    assert shape.OutlineCount() == 1 and shape.HoleCount(0) == 0
                    net['lands'].append(dict(ref=ref, layer=board.GetLayerName(layer), xy=point,
                                             outline=positions(shape.COutline(0))))
            if pad.GetAttribute() == k.PAD_ATTRIB_PTH:
                drill = pad.GetDrillSize()
                assert drill.x == drill.y
                net['holes'].append(dict(xy=point, drill_mm=drill.x/1e6))
    for track in board.GetTracks():
        net = nets.get(track.GetNetname())
        if net is None:
            continue
        point = lambda p: [p.x/1e6, p.y/1e6]
        if isinstance(track, k.PCB_VIA):
            net['holes'].append(dict(xy=point(track.GetPosition()), drill_mm=track.GetDrillValue()/1e6,
                                     via_diameter_mm=track.GetWidth(k.F_Cu)/1e6))
        else:
            assert track.GetClass() == 'PCB_TRACK'
            net['traces'].append(dict(layer=board.GetLayerName(track.GetLayer()), start=point(track.GetStart()),
                                      end=point(track.GetEnd()), width_mm=track.GetWidth()/1e6))
    return dict(pcb_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                board_thickness_mm=board.GetDesignSettings().GetBoardThickness()/1e6, nets=nets)


if __name__ == '__main__':
    board, output = map(Path, sys.argv[1:])
    output.write_text(json.dumps(extract(board), separators=(',', ':')))
