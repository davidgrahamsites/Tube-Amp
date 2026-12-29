"""Project the frozen Main board onto circular vent candidates. No board changes."""
from dataclasses import dataclass
from pathlib import Path
import json
import sys
import numpy as np
import shapely as sh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'current'))
import adapter

@dataclass(frozen=True)
class Obstacle:
    name: str
    kind: str
    layers: tuple
    shape: object
    radius: float
    setback: float

    def gap(self, point):
        return sh.distance(point, self.shape) - self.radius


def survey(main):
    """Use true pad radii and track caps. A box bounds other pad shapes."""
    board = adapter.actual('main')
    settings = adapter.read(adapter.pcb('main', '.kicad_pro'))
    rules = settings['board']['design_settings']['rules']
    edge = rules['min_copper_edge_clearance']
    assert edge == 1.0
    classes = settings['net_settings']
    spacing = {c['name']: max(edge, c['clearance']) for c in classes['classes']}
    offsets = {e['pattern']: spacing[e['netclass']] for e in classes['netclass_patterns']}
    audit = adapter.read(adapter.E/'main-audit.json')
    assert len(board.tracks) == audit['tracks'] and not board.arcs
    assert len(board.vias) == audit['vias'] and len(board.zones) == 2
    assert list(board.copper_layers) == main['layers']
    assert board.stackup.board_thickness_mm == 1.6
    shapes = []
    for pad in board.pads():
        kind = 'hole' if pad.kind == 'np_thru_hole' else 'pad'
        if pad.shape == 'circle':
            geom, radius = sh.Point(pad.x, pad.y), pad.size[0]/2
        else:
            geom, radius = sh.box(*pad.geom.bounds), 0
        shapes.append(Obstacle(pad.id, kind, tuple(pad.layers), geom, radius, offsets.get(pad.net, edge)))
    for track in board.tracks:
        shapes.append(Obstacle(track.net, 'trace', (track.layer,),
                               sh.LineString([track.start, track.end]), track.width/2, offsets[track.net]))
    for via in board.vias:
        shapes.append(Obstacle(via.net, 'via', tuple(via.layers), sh.Point(via.x,via.y),
                               via.diameter/2, offsets[via.net]))
    for zone in board.zones:
        for layer, shape in zone.fills.items():
            assert zone.net == 'GND' and shape.is_valid
            shapes.append(Obstacle(zone.net, 'fill', (layer,), shape, 0, edge))
    for ref, part in main['parts'].items():
        shapes.append(Obstacle(ref, 'box', (), sh.box(*part['box']), 0, 0))
    return shapes


def nearest(obs, point, adjust=False):
    gap, name, kind = min((o.gap(point)-(o.setback if adjust else 0), o.name, o.kind) for o in obs)
    return [round(float(gap), 6), name, kind]


def center_check(obstacles, layers, center, radius):
    c = sh.Point(center)
    out = {}
    for layer in layers:
        copper = [o for o in obstacles if layer in o.layers and o.kind != 'hole']
        out[layer] = dict(nearest=nearest(copper, c),
                          trace=nearest([o for o in copper if o.kind == 'trace'], c),
                          features_in_case_disk=sorted({o.kind+' '+o.name for o in copper if o.gap(c)<radius}))
    tails = [o for o in obstacles if o.kind == 'pad' and len(o.layers)>1]
    return dict(layers=out,nearest_pad=nearest(tails,c),
                nearest_via=nearest([o for o in obstacles if o.kind=='via'],c),
                overhead_pads=sorted(o.name for o in tails if o.gap(c)<radius),
                axis_boxes=[o.name for o in obstacles if o.kind=='box' and o.gap(c)==0],
                fills={o.layers[0]:round(o.shape.intersection(c.buffer(radius,quad_segs=256)).area,3)
                        for o in obstacles if o.kind=='fill'})


def options(obstacles, center, radius, extra=0.25):
    """Search for closest offset holes, including the radial manufacturing budget.
    Set the fill aside only for the separate revision with a new clearance window.
    """
    point = sh.Point(center)
    x, y = center
    span = 15.
    ax, ay = np.meshgrid(np.arange(round(x-span,1),x+span,.1), np.arange(round(y-span,1),y+span,.1))
    dist = np.hypot(ax-x, ay-y)
    ix = dist <= span
    p = sh.points(ax[ix],ay[ix])
    distance = dist[ix]
    local = [o for o in obstacles if o.kind!='fill' and o.gap(point)-o.setback<span+5]
    limit = np.full(len(p),5.)
    for o in local:
        limit = np.minimum(limit, o.gap(p)-o.setback)
    records = []
    for diameter in [2.,4.,6.,8.]:
        r = diameter/2 + extra
        feasible = np.nonzero(limit>=r)[0]
        if not len(feasible):
            records.append(dict(diameter=diameter,location=None))
            continue
        i = int(feasible[np.argmin(distance[feasible])])
        start = sh.Point(round(p[i].x,1),round(p[i].y,1))
        gap, ref, kind = nearest(local,start,True)
        assert gap>=r-1e-6
        records.append(dict(diameter=diameter,location=[start.x,start.y],offset=round(float(distance[i]),4),
                            margin_mm=round(gap-r,4),limiting=[ref,kind],
                            within_projected_case=bool(distance[i]+r<=radius),
                            meets_axis=bool(distance[i]+extra<=diameter/2),
                            fills_needing_clearance=[o.layers[0] for o in obstacles
                                if o.kind=='fill' and o.gap(start)<r+o.setback]))
    return records
