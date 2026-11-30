"""Compare the CB-180 native Main trial with its source board, circuit and design rules."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

import pcbnew as k
from copper_paths import shortest, track_graph

MODULE = Path(__file__).resolve().parents[1]
REVIEW = MODULE / "review"
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
NAME = "Renegade_Main"
BASE_SHA = "f27ba32fcb456a7202574b0f08748a05c2964b4eadc2ffeee4446709c05c926e"
VERTICAL = {"R2", "R3", "R8", "R10", "R11", "R13", "R14", "R16", "R18", "R19", "R33", "R34"}
PANEL = {"J3", "J4"}


def footprints(board):
    return {f.GetReference(): f for f in board.GetFootprints()}


def copper(board):
    return {
        t.m_Uuid.AsString(): (t.GetClass(), t.GetNetname(), t.GetLayer(), t.GetWidth(k.F_Cu) if isinstance(t, k.PCB_VIA) else t.GetWidth(),
                              tuple(t.GetStart()), tuple(t.GetEnd()))
        for t in board.GetTracks()
    }


def protected_paths(board):
    """Measure every reachable pad from each retained connector pin."""
    pads, network = track_graph(board, board.GetTracks())
    result = {}
    for ref, pin in (("JM903", "1"), ("JM903", "2"), ("JM903", "3"), ("JM036", "1")):
        source = ref, pin
        net = pads[source][0][0]
        lengths = {}
        for target, nodes in sorted(pads.items()):
            if target == source or not nodes or nodes[0][0] != net:
                continue
            try:
                lengths[".".join(target)] = shortest(pads, network, source, target)
            except ValueError:
                continue
        if not lengths:
            raise ValueError(f"Disconnected retained connector pin: {source}")
        result[net] = lengths
    return result


def measure(candidate, cli):
    base = MODULE / "boards" / (NAME + ".kicad_pcb")
    if sha256(base.read_bytes()).hexdigest() != BASE_SHA:
        raise ValueError("Replay against the saved CB-179 board (commit 46b9998).")
    before, trial = (k.LoadBoard(str(p)) for p in (base, candidate))
    with TemporaryDirectory(prefix="renegade-main-fit-") as temp:
        eng = Path(temp) / "engineering"
        whole = eng / "whole-amp"
        layout = whole / "three-board-layout"
        boards = layout / "boards"
        boards.mkdir(parents=True)
        (eng / "component-selection").symlink_to(MODULE.parents[1] / "component-selection")
        (whole / "pcb").symlink_to(MODULE.parent / "pcb")
        for name in ("main-sheets", "packages", "power-sheets"):
            (layout / name).symlink_to(MODULE / name)
        for ext in (".kicad_pro", ".kicad_dru", ".kicad_sch"):
            shutil.copyfile(base.with_suffix(ext), boards / (NAME + ext))
        for table in ("sym-lib-table", "fp-lib-table"):
            shutil.copyfile(base.parent / table, boards / table)
        path = boards / base.name
        shutil.copyfile(candidate, path)
        xml = boards / "main.xml"
        subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(xml),
                        str(path.with_suffix(".kicad_sch"))], capture_output=True, check=True)
        circuit = ElementTree.parse(xml)
        drc = boards / "drc.json"
        subprocess.run([cli, "pcb", "drc", "--format", "json", "--severity-all", "--all-track-errors",
                        "--schematic-parity", "-o", str(drc), str(path)], capture_output=True, check=True)
        report = json.loads(drc.read_text())

    parts = footprints(trial)
    old = footprints(before)
    required = {node.attrib["ref"] for node in circuit.findall("./components/comp")} - PANEL
    if set(parts) != required or len(parts) != len(list(trial.GetFootprints())):
        raise ValueError("Native footprints do not cover every required board reference exactly once.")
    if trial.GetBoardEdgesBoundingBox() != before.GetBoardEdgesBoundingBox():
        raise ValueError("Trial outline bounding box changed.")
    # The builder parks missing parts on a separate grid at X >= 190 mm. Check each centre
    # independently against the actual board outline. Courtyards and pad spacing use native DRC.
    outline = k.SHAPE_POLY_SET()
    if not trial.GetBoardPolygonOutlines(outline, False):
        raise ValueError("Open trial outline")
    if outline.OutlineCount() != 1:
        raise ValueError("Expected a single Main PCB perimeter.")
    perimeter = k.SHAPE_POLY_SET()
    perimeter.AddOutline(outline.Outline(0))
    outside = sorted(r for r, f in parts.items() if not perimeter.Contains(f.GetPosition()))
    off_material = [f"{r}.{p.GetNumber()}" for r, f in parts.items() if r not in outside
                    for p in f.Pads() if not outline.Contains(p.GetPosition())]
    slot_owners = {r for r, f in parts.items() if any(i.GetLayer() == k.Edge_Cuts for i in f.GraphicalItems())}
    if off_material or slot_owners != {"C928"} or outline.HoleCount(0) != 1:
        raise ValueError(f"Check laminate, capacitor slot and pads: {off_material}, {slot_owners}")
    if outline.Contains(parts["C928"].GetPosition()):
        raise ValueError("C928 lost its integral insulation slot.")
    ids = {r for r, f in parts.items() if r in old and f.GetFPIDAsString() != old[r].GetFPIDAsString()}
    if ids != VERTICAL:
        raise ValueError(f"Unexpected footprint substitutions: {sorted(ids)}")
    cap_ids = ["C801", "C802", "C803", "C804", "C923"]
    if any(r in outside or parts[r].GetFPIDAsString() != old["C801"].GetFPIDAsString() for r in cap_ids):
        raise ValueError("All five 47 uF package reservations must be inside the outline.")
    old_tracks, trial_tracks = copper(before), copper(trial)
    if any(old_tracks.get(uid) != geometry for uid, geometry in trial_tracks.items()):
        raise ValueError("Trial added or altered copper outside the retained trace group.")
    paths = protected_paths(trial)
    if paths != protected_paths(before):
        raise ValueError("A protected receiver or mixer connection changed.")
    findings = Counter(v["type"] for v in report["violations"])
    return {
        "checkpoint": "CB-180", "status": "Rejected trial. The active three-board layout remains CB-178 copper.",
        "source_board_sha256": BASE_SHA, "trial_sha256": sha256(candidate.read_bytes()).hexdigest(),
        "rules_sha256": sha256(base.with_suffix(".kicad_dru").read_bytes()).hexdigest(),
        "kicad_version": report["kicad_version"], "panel_jacks": sorted(PANEL),
        "required_board_parts": len(required), "inside_by_origin": len(parts) - len(outside),
        "component_slot": "C928 origin lies in its own isolation slot. All inboard pad centres are on laminate.",
        "parked_outside": outside, "vertical_trial_refs": sorted(ids),
        "footprint_assumptions": {
            "C923": "Use the C801 47 uF 450 V four-lead film package for a physical reservation. The schematic lacks a package. Leakage, transients and electrical selection are open.",
            "vertical": "5.08 mm upright lead pitch and 10.5 mm height allowance. Lead forming, vibration, exposed conductors and installed clearance need verification.",
        },
        "original_copper_items": len(old_tracks), "retained_copper_items": len(trial_tracks),
        "retained_copper_by_net": dict(sorted(Counter(v[1] for v in trial_tracks.values()).items())),
        "retained_connector_paths_mm": paths,
        "unconnected": len(report["unconnected_items"]), "violations": dict(sorted(findings.items())),
        "spacing": sorted(
            (dict(type=v["type"], description=v["description"], items=sorted(i["description"] for i in v["items"]))
             for v in report["violations"] if v["type"] in {"clearance", "creepage"}),
            key=lambda row: (row["type"], row["description"], row["items"]),
        ),
        "parity": dict(sorted(Counter(v["type"] for v in report["schematic_parity"]).items())),
        "hardware_verified": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=REVIEW / "main-fit-trial.kicad_pcb")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cli", default=CLI)
    args = parser.parse_args()
    result = measure(args.candidate, args.cli)
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n")
    else:
        print(json.dumps(result, indent=2))
