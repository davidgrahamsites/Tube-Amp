"""Assemble the CB-186 native trial and check the PCB against its matched PA sheet."""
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
from check_main_fit_trial import CLI, MODULE, PANEL, copper, footprints, protected_paths

TRIAL = MODULE / "review/compact-main"
CHANGED = {"C923": "12.5u", "R924": "71.5k", "R925": "71.5k", "R926": "7.50k", "R953": "28.7k"}


def assemble(root):
    if root.exists() and any(root.iterdir()):
        raise ValueError("Supply an empty directory for the trial project")
    layout = root / "engineering/whole-amp/three-board-layout"
    boards = layout / "boards"
    sheets = layout / "main-sheets"
    boards.mkdir(parents=True)
    sheets.mkdir()
    (layout.parents[1] / "component-selection").symlink_to(MODULE.parents[1] / "component-selection")
    for name in ("libraries", "pcb"):
        (layout.parent / name).symlink_to(MODULE.parent / name)
    (layout / "packages").symlink_to(MODULE / "packages")
    for sheet in (MODULE / "main-sheets").glob("*.kicad_sch"):
        source = TRIAL / sheet.name
        if source.exists():
            shutil.copyfile(source, sheets / sheet.name)
        else:
            (sheets / sheet.name).symlink_to(sheet)
    for name in ("fp-lib-table", "sym-lib-table", "Renegade_Main.kicad_sch", "Renegade_Main.kicad_pro", "Renegade_Main.kicad_dru"):
        shutil.copyfile(MODULE / "boards" / name, boards / name)
    pcb = boards / "Renegade_Main.kicad_pcb"
    shutil.copyfile(TRIAL / pcb.name, pcb)
    return pcb


def verify(root):
    pcb = assemble(root)
    with TemporaryDirectory() as temp:
        xml = Path(temp) / "main.xml"
        drc = Path(temp) / "drc.json"
        subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(xml), str(pcb.with_suffix(".kicad_sch"))], check=True, capture_output=True)
        subprocess.run([CLI, "pcb", "drc", "--format", "json", "--severity-all", "--all-track-errors", "--schematic-parity", "-o", str(drc), str(pcb)], check=True, capture_output=True)
        circuit, report = ElementTree.parse(xml), json.loads(drc.read_text())
    board = k.LoadBoard(str(pcb))
    previous = k.LoadBoard(str(MODULE / "review/main-fit-trial.kicad_pcb"))
    parts = footprints(board)
    comps = {el.get("ref"): el for el in circuit.findall("./components/comp")}
    assert set(comps) - PANEL == parts.keys()
    assert copper(previous) == copper(board) and protected_paths(previous) == protected_paths(board)
    assert board.GetBoardEdgesBoundingBox() == previous.GetBoardEdgesBoundingBox()
    poly = k.SHAPE_POLY_SET()
    assert board.GetBoardPolygonOutlines(poly, False) and poly.OutlineCount() == poly.HoleCount(0) == 1
    perimeter = k.SHAPE_POLY_SET()
    perimeter.AddOutline(poly.Outline(0))
    outside = sorted(r for r, fp in parts.items() if not perimeter.Contains(fp.GetPosition()))
    assert all(poly.Contains(p.GetPosition()) for ref, fp in parts.items() if ref not in outside for p in fp.Pads())
    assert outside == ["C22", "R12", "R21", "R23", "R4", "R5", "R7"]
    nets = {(node.get("ref"), node.get("pin")): net.get("name") for net in circuit.findall("./nets/net") for node in net.findall("node")}
    for ref, value in CHANGED.items():
        fp, comp = parts[ref], comps[ref]
        assert fp.GetValue() == comp.findtext("value") == value
        assert fp.GetFPIDAsString() == comp.findtext("footprint")
        assert all(nets[ref, p.GetNumber()] == p.GetNetname() for p in fp.Pads())
        assert fp.GetPath().AsString() == comp.find("sheetpath").get("tstamps") + comp.findtext("tstamps")
    cap = parts["C923"]
    lands = {p.GetNumber(): [k.ToMM(p.GetPosition().x), k.ToMM(p.GetPosition().y)] for p in cap.Pads()}
    assert cap.IsFlipped() and lands == {"1": [21.25, 35.0], "2": [48.75, 35.0]}
    assert all(p.GetDrillSize().x == 1500000 for p in cap.Pads())
    counts = Counter(v["type"] for v in report["violations"])
    old = json.loads((MODULE / "review/main-fit-trial.json").read_text())
    spacing = sorted((v["type"], sorted(i["description"] for i in v["items"])) for v in report["violations"] if v["type"] in {"clearance", "creepage"})
    assert spacing == sorted((v["type"], v["items"]) for v in old["spacing"])
    assert not ({"shorting_items", "courtyards_overlap", "hole_clearance"} & counts.keys())
    return dict(checkpoint="CB-186", board_sha256=sha256(pcb.read_bytes()).hexdigest(),
                pa_sheet_sha256=sha256((TRIAL / "main_pa_return.kicad_sch").read_bytes()).hexdigest(),
                required=len(parts), inboard=len(parts)-len(outside), parked=outside,
                recovered_source_parts=sorted(set(old["parked_outside"])-set(outside)), added_part="R953",
                matched_gain_values=CHANGED, C923_lands_mm=lands, unchanged_retained_copper=len(copper(board)),
                open_connections=len(report["unconnected_items"]), drc=dict(sorted(counts.items())),
                parity=dict(sorted(Counter(v["type"] for v in report["schematic_parity"]).items())),
                fabrication_release=False, prototype_tested=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        result = verify(args.project or Path(temp))
    data = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(data)
    print(data)
