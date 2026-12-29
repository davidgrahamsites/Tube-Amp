"""Identify the exact T05-B geometry. Never source analysis data from the T05-A board."""
import sys
from pathlib import Path
from collections import defaultdict
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
B = HERE.parent
CARRIER = B.parent
E = HERE / "evidence"
BOARD = B / "board/T05_Return.kicad_pcb"
PROOF = B / "evidence"
sys.path.insert(0, str(CARRIER / "current"))
import cables as base
from cables import sha, read
import signals
import junctions


def identify():
    stamp = read(PROOF / "seal.json")
    assert stamp["files"][BOARD.name] == stamp["proof"]["board_sha256"] == sha(BOARD)
    assert stamp["proof"]["loopviz"] == base.version()
    assert all(not stamp["proof"][k] for k in ["erc", "drc", "parity", "open_connections"])
    doc = read(PROOF / "intent.json")
    assert doc == read(PROOF / "identity.json")["components"]
    assert len(doc) == 61 and sum(len(row["pins"]) for row in doc.values()) == 145
    return doc


def build(thin):
    design = identify()
    board = base.geom.prepare(BOARD, thin)
    named = {}
    pads = defaultdict(list)
    assert (len(board.footprints), len(board.tracks), len(board.vias)) == (61, 204, 63)
    for pad in board.pads():
        if not pad.number:
            continue
        if pad.net.startswith("unconnected"):
            assert (pad.ref, pad.number) == ("U2", "16")
            continue
        key = pad.net.split("/")[-1]
        assert named.setdefault(key, pad.net) == pad.net and key
        pads[key].append(pad.ref + "." + pad.number)
    assert len(named) == 30 and sum(map(len, pads.values())) == 144
    assert {pin: k for k, row in pads.items() for pin in row} == {
        ref + "." + number: v for ref, row in design.items() for number, v in row["pins"].items() if v}
    return board, named, pads


def basis(paths, thin):
    with patch.object(base, "BOARD", BOARD):
        doc = base.basis([__file__, *paths], thin)
    doc["intent"] = sha(PROOF / "intent.json")
    return doc


def copper(check):
    identify()
    with (patch.object(base, "E", E), patch.object(signals, "build", build),
          patch.object(signals, "basis", basis)):
        for thin in (False, True):
            signals.run(thin, check)
    junctions.fit(BOARD, E, check)
    for name in ["signal-nominal", "signal-thin", "junctions"]:
        assert read(E / (name + ".json"))["board"] == sha(BOARD)
    print("native_b.py", "verified" if check else "solved", "2 x 26 signals, both output junctions")


if __name__ == "__main__":
    assert __debug__
    copper("--check" in sys.argv)
