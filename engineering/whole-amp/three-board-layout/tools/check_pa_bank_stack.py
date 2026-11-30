"""Measure the proposed underside PA capacitor against native C12 and the tray."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from native_sexpr import children, field, fps, parse

MODULE = Path(__file__).resolve().parents[1]
TDK = "TDK_B32776M4476J000"
PANASONIC = "Panasonic_EZPV60506MTC"


def courtyard(part, origin, underside=False):
    rect, = [shape for shape in children(part, "fp_rect") if field(shape, "layer")[1] == '"F.CrtYd"']
    corners = [tuple(map(float, field(rect, end)[1:3])) for end in ("start", "end")]
    points = [rotate90(point, origin, underside) for point in corners]
    xs, ys = zip(*points)
    return [min(xs), min(ys), max(xs), max(ys)]


def rotate90(point, origin, underside):
    # Both layouts have 90 degree rotation. Back placement reflects the local Y coordinate.
    x, y = point
    return (round(origin[0] + (-y if underside else y), 5), round(origin[1] - x, 5))


def measure():
    tray = json.loads((MODULE / "chassis.json").read_text())
    pc_file = MODULE / "boards/Renegade_PowerControl.kicad_pcb"
    board = parse(pc_file.read_text())
    c12 = fps(board)["C12"]
    assert c12[1].strip('"').endswith(":" + PANASONIC) and field(c12, "layer")[1] == '"F.Cu"'
    x, y, theta = map(float, field(c12, "at")[1:])
    assert theta == 90
    top = courtyard(c12, (x, y))
    library = MODULE / "packages/Renegade_Trial.pretty"
    bottom = parse((library / (TDK + ".kicad_mod")).read_text())
    local_pads = [tuple(map(float, field(pad, "at")[1:3])) for pad in children(bottom, "pad")]
    sites = []
    for half_mm in range(29, 38):
        origin = (half_mm / 2, 39.5)
        xy = [rotate90(pad, origin, True) for pad in local_pads]
        inside = sum(top[0] < px < top[2] and top[1] < py < top[3] for px, py in xy)
        sites.append(dict(x_mm=origin[0], y_mm=origin[1], courtyard_xyxy_mm=courtyard(bottom, origin, True),
                          pads_inside_C12_courtyard=inside))
        assert len(xy) == 4 and inside == 4
    available = tray["outer_xyz"][2] - 2 * tray["wall"]
    thickness = float(field(field(board, "general"), "thickness")[1])
    stack = 40 + 1 + thickness + 42.5
    return dict(checkpoint="CB-181", board_sha256=sha256(pc_file.read_bytes()).hexdigest(),
                native_C12_courtyard_xyxy_mm=top, underside_sites=sites,
                Panasonic_C12_nominal_height_mm=40, Panasonic_height_tolerance_mm=1,
                TDK_bank_max_height_mm=42.5, pcb_mm=thickness, usable_tray_mm=available,
                required_stack_mm=round(stack, 3), clearance_at_max_mm=round(available-stack, 3),
                disposition="Reject every tested underside site beneath C12. Four bank capacitors stay on Main.",
                sources=["https://industrial.panasonic.com/cdbs/www-data/pdf/RDL0000/RDL0000C251.pdf",
                         "https://www.tdk-electronics.tdk.com/inf/20/20/ds/MKP_B32774M_778M.pdf"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = json.dumps(measure(), indent=2) + "\n"
    if args.output:
        args.output.write_text(data)
    else:
        print(data, end="")
