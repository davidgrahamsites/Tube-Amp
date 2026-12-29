"""Check the loose-fixture wire list against the carrier copper and the timer parts list."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree


AUX = Path(__file__).resolve().parents[1]
PARTS = AUX.parents[1] / "component-selection/current-build/mute-bench-parts.json"
WIRES = AUX / "results/central-timer-wiring.csv"


def check(board):
    timing = json.loads(PARTS.read_text())["central_timing"]
    assert sha256(board.read_bytes()).hexdigest() == timing["carrier_cad"]["sha256"]
    copper = {}
    for signal in ElementTree.parse(board).findall(".//board/signals/signal"):
        contacts = {ref.get("element"): ref.get("pad") for ref in signal.findall("contactref")}
        if "U$1" in contacts:
            header, = [name for name in contacts if name in ("JP1", "JP2")]
            copper[int(contacts["U$1"])] = f"{header}-{contacts[header]}"
    assert len(copper) == len(set(copper.values())) == 6

    with WIRES.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    terminals = {}
    for row in rows:
        for terminal in row["Terminals"].split("; "):
            assert terminal not in terminals, terminal
            terminals[terminal] = row["Net"]

    # ADI component-side pin order. Clock leg 5 occupies site 6 on the universal front.
    nets = {"CLK": ["+3V3", "GND", "CLK_SET", "+3V3", "NC_CLOCK", "OSC"]}
    for timer in ("A", "B"):
        nets[timer] = ["TRIG", "GND", "SET_" + timer, "DIV_" + timer, "+3V3", "OUT_" + timer]
    expected = {f"{chip}.{copper[site]}": net for chip, pins in nets.items()
                for site, net in enumerate(pins, 1)}
    expected.update({"Supply 3.3V": "+3V3", "Supply return": "GND", "LINK.1": "OSC",
                     "LINK.2": "TRIG", "TP_A": "OUT_A", "TP_B": "OUT_B"})
    passive_parts = {"RCLK": ("RT0603BRD0743K2L", "+3V3", "CLK_SET"),
                     "CCLK": ("CC0603KRX7R9BB104", "+3V3", "GND")}
    for timer in ("A", "B"):
        prefix = "R" + timer + "_"
        passive_parts.update({
            prefix + "SET": ("RN73C1J158KBTD", "SET_" + timer, "GND"),
            prefix + "TOP": ("RC0603FR-07976KL", "+3V3", "DIV_" + timer),
            prefix + "BOTTOM": ("RT0603BRD07102KL", "DIV_" + timer, "GND"),
            prefix + "TRIG": ("RT0603BRD07750KL", "TRIG", "GND"),
            "C" + timer: ("CC0603KRX7R9BB104", "+3V3", "GND")})
    quantities = Counter()
    for ref, (mpn, first, second) in passive_parts.items():
        quantities[mpn] += 1
        expected[ref + ".1"], expected[ref + ".2"] = first, second
    planned = {p["mpn"]: p["fit_pcs"] for p in timing["parts"] if p["package"] == "0603"}
    assert quantities == planned, "Passive purchase quantities differ from the wired circuit"
    assert terminals == expected, sorted(expected.items() ^ terminals.items())
    assert list(terminals.values()).count("NC_CLOCK") == 1
    return f"Checked 17 chip legs, the empty clock site, {sum(quantities.values())} passives and {len(rows)} named nets."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path, help="Pinned Adafruit 6-pin SOT-23.brd from the parts record")
    print(check(parser.parse_args().board))
