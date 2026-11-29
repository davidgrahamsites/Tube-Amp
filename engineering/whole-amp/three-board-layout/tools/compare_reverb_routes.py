"""Compare two KiCad 10 track layouts. Requires Python with Shapely 2."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import sys

from shapely.geometry import LineString
from shapely.ops import unary_union

DRY = {'PA_RETURN_TO_MIX', 'IN_AC', 'MIX_OUT'}
SENSITIVE = {'SEND_IN', 'REC_IN', 'TANK_OUT', 'WET_AC', 'SUM_INV'}


def projected_lengths(segments):
    """Measure each dry centreline once per screen, even near multiple traces."""
    near = parallel = 0.0
    for net, layer, line, angle in segments:
        if net not in DRY:
            continue
        regions = []
        parallel_regions = []
        for other_net, other_layer, other, other_angle in segments:
            if other_net not in SENSITIVE or other_layer == layer or line.distance(other) > 2:
                continue
            region = other.buffer(2)
            regions.append(region)
            if abs(math.sin(other_angle - angle)) <= math.sin(math.radians(5)):
                parallel_regions.append(region)
        near += line.intersection(unary_union(regions)).length
        parallel += line.intersection(unary_union(parallel_regions)).length
    return round(near, 3), round(parallel, 3)


def metrics(path):
    board = Path(path).read_text()
    if re.search(r'^\t\(arc\s', board, re.M):
        raise ValueError('Curved tracks require an arc-aware length calculation')
    segments, locked = [], []
    lengths = defaultdict(float)
    vias = 0
    for match in re.finditer(r'^\t\((segment|via)\n.*?^\t\)', board, re.M | re.S):
        if match[1] == 'via':
            vias += 1
            continue
        item = match[0]
        net = re.search(r'\(net "([^"]+)"\)', item)[1]
        layer = re.search(r'\(layer "([^"]+)"\)', item)[1]
        width = float(re.search(r'\(width ([^)]+)\)', item)[1])
        ends = [tuple(map(float, re.search(r'\(' + field + r' ([^ ]+) ([^)]+)', item).groups()))
                for field in ('start', 'end')]
        line = LineString(ends)
        (x1, y1), (x2, y2) = ends
        segments.append((net, layer, line, math.atan2(y2-y1, x2-x1)))
        lengths[net] += line.length
        if '(locked yes)' in item:
            locked.append([net, width, layer, sorted(ends)])
    assert DRY | SENSITIVE <= lengths.keys()
    near, parallel = projected_lengths(segments)
    geometry = json.dumps(sorted(locked), separators=(',', ':')).encode()
    return dict(tracks=len(segments), vias=vias, all_mm=round(sum(lengths.values()), 3),
                dry_mm=round(sum(lengths[n] for n in DRY), 3),
                selected_net_mm={n:round(lengths[n], 3) for n in sorted(DRY | SENSITIVE)},
                opposite_layer_dry_near_sensitive_mm=near,
                opposite_layer_dry_near_parallel_sensitive_mm=parallel,
                locked_segments=len(locked), locked_geometry_sha256=hashlib.sha256(geometry).hexdigest())


if __name__ == '__main__':
    previous, current = sys.argv[1:]
    print(json.dumps({'previous':metrics(previous), 'current':metrics(current)}, indent=2))
