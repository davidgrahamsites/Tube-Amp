"""Count open ground and other connections on the frozen Renegade board revision."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

import pcbnew
from tempfile import TemporaryDirectory

MODULE = Path(__file__).resolve().parents[1]
REVIEW = MODULE / "review"
DEFAULT_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"


def read_board(cli, board, prior, temp_dir):
    identity = sha256(board.read_bytes()).hexdigest()
    if identity != prior["sha256"]:
        raise ValueError(f"Board differs from placement evidence: {board.name}")
    report = temp_dir / f"{board.stem}.json"
    subprocess.run([cli, "pcb", "drc", "--format", "json", "--severity-all",
                    "--all-track-errors", "-o", str(report), str(board)], check=True)
    native = json.loads(report.read_text())
    edges = Counter()
    for edge in native["unconnected_items"]:
        endpoints = [re.search(r"\[([^\]]+)\]", item["description"]) for item in edge["items"]]
        if len(endpoints) != 2 or any(match is None for match in endpoints):
            raise ValueError(f"Missing net name on an open connection: {edge}")
        first, second = [match.group(1) for match in endpoints]
        if first != second:
            raise ValueError(f"Different nets at the ends of an open connection: {edge}")
        edges[first] += 1
    total = sum(edges.values())
    if total != prior["unconnected"] or sha256(board.read_bytes()).hexdigest() != identity:
        raise ValueError(f"Connectivity or board identity changed: {board.name}")
    return {"sha256": identity, "kicad": native["kicad_version"], "open_connections": total,
            "ground": edges["GND"], "other": total - edges["GND"],
            "by_net": dict(sorted(edges.items())),
            "other_findings": dict(Counter(row["type"] for row in native["violations"]))}


def power_header_rings(board_path):
    """Check centered round holes in the frozen board against JLCPCB's 2 oz table."""
    board = pcbnew.LoadBoard(str(board_path))
    shapes = {pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_RECT,
              pcbnew.PAD_SHAPE_OVAL, pcbnew.PAD_SHAPE_ROUNDRECT}
    total = 0
    undersize = []
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
                continue
            drill = pad.GetDrillSize()
            offset = pad.GetOffset()
            if (drill.x != drill.y or offset.x or offset.y or pad.GetShape() not in shapes):
                raise ValueError(f"Review annulus geometry for {footprint.GetReference()} pin {pad.GetNumber()}")
            total += 1
            size = pad.GetSize()
            ring_mm = pcbnew.ToMM(min(size.x, size.y) - drill.x) / 2
            if ring_mm < 0.254:
                undersize.append({"pad": f"{footprint.GetReference()}.{pad.GetNumber()}",
                                  "land_mm": [pcbnew.ToMM(size.x), pcbnew.ToMM(size.y)],
                                  "hole_mm": pcbnew.ToMM(drill.x), "ring_mm": ring_mm})
    return {"checked_plated_component_pads": total, "shop_minimum_ring_mm": 0.254,
            "below_minimum": sorted(undersize, key=lambda item: item["pad"]),
            "source": "https://jlcpcb.com/capabilities/pcb-capabilities"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default=os.environ.get("KICAD_CLI", DEFAULT_CLI))
    args = parser.parse_args()
    prior = json.loads((REVIEW / "placement-checks.json").read_text())
    with TemporaryDirectory() as scratch:
        boards = {name: read_board(args.cli, MODULE / "boards" / f"Renegade_{name}.kicad_pcb",
                                   expected, Path(scratch)) for name, expected in prior["boards"].items()}
    evidence = {"checkpoint": "CB-451", "hardware_verified": False, "boards": boards,
                "power_header_ring_check": power_header_rings(MODULE / "boards/Renegade_PowerControl.kicad_pcb"),
                "method": "Count each KiCad unconnected-items edge once. Both endpoints must name the same net. Only the literal GND net is counted as circuit common. No copper fill or layout change."}
    output = REVIEW / "ground-layer-feasibility.json"
    pending = output.with_suffix(".tmp")
    pending.write_text(json.dumps(evidence, indent=2) + "\n")
    pending.replace(output)


if __name__ == "__main__":
    main()
