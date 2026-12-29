"""Inspect only the refilled trial. Keep both perimeter rules and both copper-only windows."""
from collections import Counter
from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"mating/factory"))
from inspect_board import actual_copper, contour, feature, k, validate
from work import E, CACHE, SOURCE, read, sha


def verify(path):
    assert path.resolve().is_relative_to(CACHE.resolve()) and path.name==SOURCE.name
    board = k.LoadBoard(str(path))
    input = read(path.parent.parent/"inspect.json")
    plan = input["plan"]
    reference = ROOT/"spread/evidence"
    before = read(reference/"checks.json")["audit"]
    geometry = read(reference/"power-geometry.json")
    refs = {fp.GetReference():fp for fp in board.GetFootprints()}
    assert len(refs)==212 and {n:feature(fp) for n,fp in refs.items()}==geometry["parts"]
    assert all(p.Reference().IsVisible() for p in refs.values())
    pts = geometry["outline"]
    assert contour(board)==Counter((tuple(a),tuple(b)) for a,b in zip(pts,pts[1:]+pts[:1]))
    copper = actual_copper(board,geometry,plan)
    routes = read(E/"power-routing.json")
    routes["tracks"] = [t for i,t in enumerate(routes["tracks"]) if i not in plan["remove_track_indices"]]+plan["tracks"]
    copper.update(validate.copper(board,routes))
    assert copper["tracks"]==1017 and copper["vias"]==79
    modified = [(a["name"],a["layer"]) for a,b in zip(before["copper"]["planes"],copper["planes"]) if a!=b]
    assert modified==[("GND","In6.Cu")],modified
    rules = {z.GetZoneName():z for z in board.Zones() if z.GetIsRuleArea()}
    assert set(rules)==set(input["windows"])|{"Inset25","Inset55"}
    for n,z in rules.items():
        assert not any((z.GetDoNotAllowTracks(),z.GetDoNotAllowVias(),
                        z.GetDoNotAllowPads(),z.GetDoNotAllowFootprints()))
        assert z.GetDoNotAllowZoneFills()==(n in input["windows"])
        if n in input["windows"]:
            assert z.GetLayer()==k.In6_Cu and len(z.GetLayerSet().Seq())==1
    return dict(board_hash=sha(path),copper=copper,rules=sorted(rules),layers=8,matched_positions=len(refs),
                fixed_edges=len(pts),changed_plane_areas=modified)


if __name__=="__main__":
    print("hv_native.py  /  isolated fill check and independent track count",flush=True)
    path = Path(sys.argv[1])
    info = verify(path)
    (path.parent.parent/"audit.json").write_text(json.dumps(info,indent=2)+"\n")
    print(info["board_hash"],info["copper"]["planes"],flush=True)

