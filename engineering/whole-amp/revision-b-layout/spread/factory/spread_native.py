"""Reopen the refilled board. Check the actual tracks, placements and contacts."""
from collections import Counter
import json
from pathlib import Path
import sys

from spread_plan import E, OUT, SOURCE, changes, read, sha
from work import ALTERNATE, CACHE
from inspect_board import actual_copper, contour, feature, k, validate


def inspect(path):
    assert path.resolve().is_relative_to(CACHE.resolve()) and path.name==SOURCE.name
    board = k.LoadBoard(str(path))
    _,_,plan = changes()
    geometry = read(OUT / "power-geometry.json")
    base = read(OUT / "checks.json")["audit"]
    assert geometry["pcb_hash"]==base["board_hash"]
    profile = geometry["outline"]
    edges = Counter((tuple(a),tuple(b)) for a,b in zip(profile,profile[1:]+profile[:1]))
    assert edges==contour(board)
    refs = {fp.GetReference():fp for fp in board.GetFootprints()}
    actual = {n:feature(p) for n,p in refs.items()}
    assert len(refs)==212 and actual==geometry["parts"]
    assert all(refs[n].Reference().IsVisible() for n in refs)
    assert Counter(board.GetLayerName(p.Reference().GetLayer()) for p in refs.values())==base["legends_by_face"]
    source = read(E/"power-source.json")["positions"]
    pins = Counter()
    contacts = Counter()
    for name,fp in refs.items():
        entry = source[name]
        fid = fp.GetFPID()
        expected = ALTERNATE if name in ("D3","D4","D5","D6") else entry["footprint"]
        assert str(fid.GetLibNickname())+":"+str(fid.GetLibItemName())==expected
        assert entry["value"]==fp.GetValue()
        assignments = {}
        for pad in fp.Pads():
            num = pad.GetNumber()
            if not num:
                continue
            net = pad.GetNetname()
            net = "" if net.startswith("unconnected-(") else net
            assert assignments.get(num,net)==net
            assignments[num] = net
            if net and (pad.IsOnLayer(k.F_Mask) or pad.IsOnLayer(k.B_Mask) or pad.GetDrillSize().x):
                contacts[net]+=1
        assert assignments==entry["pins"]
        pins.update(v for v in assignments.values() if v)
    assert set(contacts)==set(pins)
    assert len(pins)==base["connectivity"]["nets"]
    assert sum(contacts.values())-len(pins)==base["connectivity"]["connections"]
    copper = actual_copper(board,geometry,plan)
    raw = read(E / "power-routing.json")
    raw["tracks"] = [t for i,t in enumerate(raw["tracks"]) if i not in plan["remove_track_indices"]]+plan["tracks"]
    copper.update(validate.copper(board,raw))
    assert copper["planes"]==base["copper"]["planes"]
    assert len([z for z in board.Zones() if z.GetIsRuleArea()])==2
    return dict(board_hash=sha(path), changed={n:actual[n] for n in base["changed"]},
                all_parts_equal_to_plug=len(actual), fixed_from_B1=base["fixed"],
                vias_equal_to_plug=copper["vias"], edges_unchanged=len(edges), copper=copper,
                rule_zones=2, nets=len(pins), connections=sum(contacts.values())-len(pins))


if __name__=="__main__":
    print("spread_native.py  /  independent reload of the copper trial",flush=True)
    file = Path(sys.argv[1])
    receipt = inspect(file)
    (file.parent.parent/"spread-audit.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(receipt["board_hash"],receipt["copper"]["tracks"],flush=True)

