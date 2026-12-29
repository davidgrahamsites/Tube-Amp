"""Build the SQP10 library drawing, placements and matching native board edits."""
from pathlib import Path
import sexpdata as sx
from fit_native import (SRC, BOARD, OLD, NEW, SYMBOL, LOGIC, PRETTY, inputs, children,
                    one, footprint, Copper)
from route import route
from mating_fit import MOVES, MARKS, vh_routes

POSITIONS = {**MOVES, "R803": (379, 42, -90), "R804": (334.15, 78.5, 180),
             "J1105": (123.945, 75.7, 0), "C26": (117.25, 7.75, -90), "J1104": (266.7, 40.375, -90),
             "JP026": (298.205, 43.5, 180), "C27": (283.2, 60.75, 90),
             "JP027": (251.4, 70.385, -90)}
REFS = {"R803": (28, 6.5, 90), "R804": (28, -6.5, 0), "C27": (3.5, 5.75, 90),
        "R231": (3.184, -0.75, 90)}
DESCRIPTION = ("Yageo SQP10AJB-8R2. Maximum case 49.5 x 10.5 x 10 mm. "
               "56 mm trial pitch. Verify the formed leads and body lift.")
RECTS = {"F.CrtYd": (-1.8, -5.75, 57.8, 5.75), "F.Fab": (3.25, -5.25, 52.75, 5.25)}


def resize(part):
    part[1] = part[1].replace(OLD, NEW)
    one(part, "descr")[1] = DESCRIPTION
    for item in children(part, "fp_rect"):
        limits = RECTS[one(item, "layer")[1]]
        one(item, "start")[1:] = limits[:2]
        one(item, "end")[1:] = limits[2:]
    for item in children(part, "pad"):
        one(item, "at")[1] = 56 if item[1] == "2" else 0
    for item in children(part, "property"):
        if item[1] in {"Reference", "Value"}:
            item[2] = item[2].replace(OLD, NEW)
            one(item, "at")[1:3] = [28, -6.5 if item[1] == "Reference" else 6.5]


def edit(board, ref, pos):
    raw = footprint(board, ref)
    part = sx.loads(raw)
    if ref in ("R803", "R804"):
        resize(part)
    x, y, angle = pos
    one(part, "at")[1:] = [x, y, angle]
    for pad in children(part, "pad"):
        one(pad, "at")[3:] = [angle]
    for field in children(part, "property"):
        if field[1] == "Reference":
            if ref in REFS:
                one(field, "at")[1:] = REFS[ref]
        else:
            one(field, "at")[3:] = [angle]
    return board.replace(raw, sx.dumps(part), 1)


def build(dest):
    known = inputs()
    for key in known:
        path = Path(key)
        output = dest / path
        output.parent.mkdir(parents=True, exist_ok=True)
        file = SRC / path
        if path in {SYMBOL, LOGIC}:
            src = file.read_text()
            assert src.count(OLD) == (1 if path == SYMBOL else 3)
            output.write_text(src.replace(OLD, NEW))
        elif path == PRETTY / (OLD + ".kicad_mod"):
            module = sx.loads(file.read_text())
            resize(module)
            output.with_name(NEW + ".kicad_mod").write_text(sx.dumps(module) + "\n")
        elif path != BOARD:
            output.write_bytes(file.read_bytes())
    board = (SRC / BOARD).read_text()
    for ref, pos in POSITIONS.items():
        board = edit(board, ref, pos)
    board = edit(board, "R231", (306.2, 39.4, 180))
    for old, new in MARKS + [("251.4 67.935", "251.4 68.135"), ("121.695 73.7", "121.695 75.7"), ("266.5 39.325", "266.7 38.125"),
                     ("294.555 43.5", "295.955 43.5")]:
        token = f"(at {old}"
        assert board.count(token) == 1
        board = board.replace(token, f"(at {new}")
    copper = Copper(board)
    route(copper)
    vh_routes(copper)
    (dest / BOARD).write_text(copper.finish())
    return known, copper
