"""Build F drilled core/foil geometry. Check the J7 drill pair and removed R1 via separately."""
from shapely import Point,union_all
from shapely.affinity import translate
from math import pi,sin


def added_drill_area():
    # Match the 128-sided drill boundary used by the thermal discretization.
    return 64*sin(2*pi/128)*(2*(.85/2)**2-(.30/2)**2)


def geometry(board):
    holes, plating = [], []
    by_layer = {k: [] for k in board.copper_layers}
    for pad in [*board.pads(), *board.vias]:
        if pad.drill:
            holes.append(Point(pad.x, pad.y).buffer(pad.drill/2, quad_segs=32))
            if pad.layers:
                plating.append((pad.x-90, pad.y-65, pad.drill))
        for layer in pad.layers:
            by_layer[layer].append(pad.geom)
    for trace in board.tracks:
        by_layer[trace.layer].append(trace.geom)
    for zone in board.zones:
        for layer, fill in zone.fills.items():
            by_layer[layer].append(fill)
    assert len(plating) == 86 and len(holes) == 90
    local = lambda shape: translate(shape, xoff=-90, yoff=-65)
    core = local(board.edge.difference(union_all(holes)))
    foils = [local(union_all(by_layer[k])).intersection(core) for k in board.copper_layers]
    assert core.bounds == (0., 0., 108., 64.) and core.is_valid
    assert all(p.is_valid and 0 < p.area < core.area for p in foils)
    assert abs(foils[1].area - foils[3].area) < 1.e-7
    for layer, foil in zip(board.copper_layers, foils, strict=True):
        occupied = local(union_all([p.geom for p in board.pads() if layer in p.layers])).intersection(core)
        assert occupied.difference(foil).area < 1.e-6 and foil.area > occupied.area
    return core, foils, plating
