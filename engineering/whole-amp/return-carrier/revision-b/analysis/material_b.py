"""Reuse the heat grid with the two extra shunt pads and plated returns on T05-B."""
import sys
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
from dataclasses import replace
import numpy as np
from shapely import Point, union_all
from shapely.affinity import translate
import native_b as native
from native_b import BOARD, E, CARRIER, sha, read

sys.path.insert(0, str(CARRIER/"thermal"))
import material as common
import plate

original = common.source


def identity():
    with patch.object(common, "BOARD", BOARD):
        return {**original(), **{p.name: sha(p) for p in map(Path, [__file__, native.__file__])}}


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
    assert len(plating) == 85 and len(holes) == 89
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


def terminals(board, grid):
    # Evaluate the identical solder-area rule on overlapping 55-site groups.
    # Preserve all geometry in grid. Only the list of terminal queries changes.
    def subset(skip):
        parts = [p for p in board.footprints if p.ref not in skip]
        return plate.terminals(replace(board, footprints=parts), grid)
    ref = subset({"R15", "R16"})
    other = subset({"R1", "R2"})
    for key in ref.keys() & other.keys():
        assert all(np.array_equal(a, b) for a, b in zip(ref[key], other[key], strict=True))
    result = {**ref, **other}
    assert set(result) == {p.ref for p in board.footprints if not p.ref.startswith("H")}
    assert len(result) == 57
    return result


@contextmanager
def adapted():
    with (patch.object(common, "geometry", geometry), patch.object(common, "E", E),
          patch.object(common.c, "build", native.build), patch.object(common, "source", identity)):
        yield


def load(folder, thin, step):
    with adapted():
        return common.load(folder/"carrier-b", thin, step)


def area_check(board, delta):
    # The In2 zone loses both clearances. Each GND annulus still conducts heat on that layer.
    proof = read(native.PROOF / "geometry.json")
    assert proof["trial_sha256"] == sha(BOARD)
    rings, drilled = [], []
    for data in proof["changes"].values():
        x, y = data["ground_via_mm"]
        hole, = [p for p in board.vias if abs(p.x-90-x)<1.e-6 and abs(p.y-65-y)<1.e-6]
        assert hole.net == "GND" and len(hole.layers) == 4 and hole.drill == .3
        drill = Point(hole.x, hole.y).buffer(hole.drill/2, quad_segs=32)
        rings.append(hole.geom.difference(drill).area)
        drilled.append(drill.area)
    lost = proof["In2_before_mm2"] - proof["In2_after_mm2"]
    assert abs(lost - sum(proof["In2_openings_mm2"])) < 1.e-6
    assert abs(delta[2] - (lost-sum(rings))) < 1.e-6
    assert abs(delta[1] - sum(drilled)) < 1.e-6
    assert abs(delta[1] - delta[3]) < 1.e-7 and delta[0] < 0


def make(folder, check):
    for thin in [False, True]:
        with adapted():
            common.make(folder/"carrier-b", thin, check)
        label = "thin" if thin else "nominal"
        before = read(CARRIER / ("evidence/material-" + label + ".json"))
        result = read(E / ("material-" + label + ".json"))
        delta = np.subtract(before["layers_mm2"], result["layers_mm2"])
        assert result["inputs"][BOARD.name] == sha(BOARD)
        assert result["plated"] == before["plated"]+2 == 85
        b, _, _ = native.build(thin)
        area_check(b, delta)
        for step in common.H:
            grid = common.solid.Grid.create("T05", load(folder, thin, step), 0)
            pads = terminals(b, grid)
            assert all(abs(weights.sum()-1) < 1.e-10 for _, weights in pads.values())
            del grid
        print("material_b.py", label, delta.tolist(), len(pads), flush=True)


if __name__ == "__main__":
    assert __debug__
    make(Path(sys.argv[1]), "--check" in sys.argv)
