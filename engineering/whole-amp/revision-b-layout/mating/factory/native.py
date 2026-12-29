"""Keep J1109 fixed. Move nearby footprints on the isolated board. Keep existing schematic paths and pin IDs."""
from pathlib import Path
import json
import sys
from work import B1, SOURCE, PLAN, E, CACHE, read, sha, trim

sys.path.insert(0, str(B1 / "native"))
from assemble import k
import copper
import legends


def form(root):
    assert root.resolve().is_relative_to(CACHE.resolve())
    file = root / "power" / SOURCE.name
    assert not file.is_symlink() and file.resolve().is_relative_to(root.resolve())
    plan = read(PLAN)
    assert sha(E / "power-routing.json") == plan["routing"]
    trim(root)
    b = k.LoadBoard(str(file))
    fp = {part.GetReference(): part for part in b.GetFootprints()}
    assert len(fp) == 212
    for name, (x, y, angle) in plan["origins"].items():
        if name == "J1109":
            continue
        fp[name].SetPosition(k.VECTOR2I(round(x * 1e6), round(y * 1e6)))
        fp[name].SetOrientationDegrees(angle)
    nets = {t[0]: b.FindNet(t[0]) for t in plan["tracks"]}
    copper.add(b, "power/j1109", nets, dict(tracks=plan["tracks"], vias=[]))
    for f in fp.values():
        f.Reference().SetVisible(False)
    labels = legends.apply(b, "power", read(B1 / "placement/datum.json")["power"]["outline"])
    assert all(labels["refs"].values()) and all(labels["pin_one"].values())
    assert len(labels["pin_one"]) == 26
    (root / "marks.json").write_text(json.dumps(labels))
    k.SaveBoard(str(file), b)


if __name__ == "__main__":
    print("native.py  /  isolated J1109 layout", flush=True)
    form(Path(sys.argv[1]))
