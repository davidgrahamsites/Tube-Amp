"""Read the installed KiCad library and report physical pads in top-view millimeters."""
from collections import Counter
import hashlib
from pathlib import Path
import pcbnew
from package_map import AQY

HERE = Path(__file__).resolve().parent
STOCK = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
OLD = HERE.parents[1] / "revision-f" / "board" / "T05_Study.pretty"


def inspect_land(footprint):
    library, name = footprint.split(":")
    local = library == "G_Control"
    directory = (HERE if local else STOCK) / (library + ".pretty")
    source = (directory / (name + ".kicad_mod")).read_bytes()
    if local:
        assert source == (OLD / (name + ".kicad_mod")).read_bytes()
    part = pcbnew.FootprintLoad(str(directory), name)
    assert part and part.GetFPID().GetLibItemName() == name
    pads = []
    for pad in part.Pads():
        drill = pad.GetDrillSize().x / 1e6
        assert pad.IsOnLayer(pcbnew.F_Cu) and pad.IsOnLayer(pcbnew.F_Mask)
        assert pad.IsOnLayer(pcbnew.F_Paste) == (drill == 0)
        assert pad.IsOnLayer(pcbnew.B_Cu) == (drill > 0)
        assert pad.GetOrientationDegrees() % 90 == 0
        x, y = (pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6)
        w, h = (pad.GetSize().x / 1e6, pad.GetSize().y / 1e6)
        if pad.GetOrientationDegrees() % 180:
            w, h = h, w
        pads.append([pad.GetNumber(), x, y, w, h, drill])
    pads.sort(key=lambda row: (int(row[0]), row[1]))
    assert len({(row[1], row[2]) for row in pads}) == len(pads)
    if footprint == AQY:
        assert pads == [[str(i), x, y, 1.2, 0.8, 0] for i, (x, y) in enumerate(
            [(-3, -1.27), (-3, 1.27), (3, 1.27), (3, -1.27)], 1)]
    if name.startswith("CP_Radial"):
        assert pads == [["1", 0, 0, 1.6, 1.6, 0.8], ["2", 3.5, 0, 1.6, 1.6, 0.8]]
        assert next(p for p in part.Pads() if p.GetNumber() == "1").GetShape() in (pcbnew.PAD_SHAPE_RECT, pcbnew.PAD_SHAPE_ROUNDRECT)
    if name.startswith("SOT-223"):
        assert [p for p in pads if p[0] == "2"] == [
            ["2", -3.15, 0, 2, 1.5, 0], ["2", 3.15, 0, 2, 3.8, 0]]
    if name.startswith("D_"):
        assert [r[0] for r in pads] == ["1", "2"] and pads[0][1] < 0 < pads[1][1]
    if name.startswith(("SOT-23", "TSOT-23", "TSSOP")):
        a, b = pads[:2]
        assert a[1] == b[1] < 0
        pitch = 0.65 if name.startswith("TSSOP") else 1.90 if name == "SOT-23" else 0.95
        assert abs(b[2] - a[2] - pitch) < 1e-8
        assert all(p[1] < 0 if i < (len(pads)+1)//2 else p[1] > 0 for i, p in enumerate(pads))
    return {"sha256": hashlib.sha256(source).hexdigest(), "pads": pads}


def read_patterns(mapping):
    result = {}
    for footprint in sorted({r["footprint"] for r in mapping.values()}):
        result[footprint] = inspect_land(footprint)
    for ref, part in mapping.items():
        land = result[part["footprint"]]
        assert Counter(p[0] for p in land["pads"]) == Counter(part["pad"].values()), ref
    return {"kicad": pcbnew.GetBuildVersion(), "patterns": result,
            "columns": ["pad", "x_mm", "y_mm", "sx_mm", "sy_mm", "drill_mm"]}


if __name__ == "__main__":
    from package_map import package_map
    data = read_patterns(package_map())
    print("KiCad", data["kicad"], len(data["patterns"]), "native footprints checked")
