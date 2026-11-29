"""Compare the standalone switch-input schematic to the active Power and Control board."""

from collections import Counter
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import pcbnew

from check_power_capture import BOARD, CLI, MODULE, digest

SHEET = MODULE / "power-sheets/switch_ports.kicad_sch"
PARTS = {"JC023", "JC024", "JC025", "JC026", "C301", "C311", "D301", "D302", "D311", "D312",
         "R301", "R302", "R303", "R304", "R311", "R312", "R313", "R314"}
BOUNDARY = {"DB_CH_INPUT": ("R304", "1"), "DB_REV_INPUT": ("R314", "3")}


def verify():
    board = pcbnew.LoadBoard(str(BOARD))
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        netlist, erc = tmp / "switch.xml", tmp / "erc.json"
        for options in (["export", "netlist", "--format", "kicadxml", "-o", netlist],
                        ["erc", "--format", "json", "--severity-all", "-o", erc],
                        ["export", "svg", "-o", tmp]):
            subprocess.run([CLI, "sch", *options, SHEET], check=True, stdout=subprocess.DEVNULL)
        schematic = ET.parse(netlist)
        parts = {part.get("ref"): part for part in schematic.findall("./components/comp")}
        assert set(parts) == PARTS
        native = {}
        for ref, part in parts.items():
            fp = board.FindFootprintByReference(ref)
            assert (fp.GetValue(), fp.GetFPIDAsString()) == (part.findtext("value"), part.findtext("footprint")), ref
            assert fp.GetPath().AsString().split("/")[-1] == part.findtext("tstamps"), ref
            for pad in fp.Pads():
                native[(ref, pad.GetNumber())] = pad.GetNetname()
        pins = {}
        for net in schematic.findall("./nets/net"):
            for pin in net.findall("node"):
                key = (pin.get("ref"), pin.get("pin"))
                assert key not in pins
                pins[key] = net.get("name").removeprefix("/")
        assert pins == native and len(pins) == 36
        ends = {}
        for net, (resistor, gate_pin) in BOUNDARY.items():
            assert pins[resistor, "2"] == net
            assert board.FindFootprintByReference("U1").FindPadByNumber(gate_pin).GetNetname() == net
            ends[net] = [resistor + ".2", "U1." + gate_pin]
        violations = [v for page in json.loads(erc.read_text())["sheets"] for v in page["violations"]]
        warnings = Counter((v["severity"], v["type"], item["description"])
                           for v in violations for item in v["items"])
        assert warnings == Counter(("warning", "isolated_pin_label", f"Global Label '{net}'") for net in BOUNDARY)
        drawing = (tmp / "switch_ports.svg").read_text()
        (MODULE / "review/switch-ports.svg").write_text("\n".join(line.rstrip() for line in drawing.splitlines()) + "\n")
    return dict(standalone=True, board_sha256=digest(BOARD), schematic_sha256=digest(SHEET),
                components=len(parts), matched_pins=len(pins), boundary_receivers=ends,
                erc_boundary_warnings=sorted(item for _, _, item in warnings),
                pins={f"{ref}.{number}": net for (ref, number), net in sorted(pins.items())})


if __name__ == "__main__":
    evidence = verify()
    (MODULE / "review/switch-port-capture.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(evidence["matched_pins"], "matched pins;", len(evidence["erc_boundary_warnings"]), "boundary ports")
