"""Trace each held Reverb footprint to its circuit job and latest purchase action."""
import csv
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
AMP = ROOT / "engineering/whole-amp"
SIM = AMP / "simulation"
CIRCUIT = AMP / "reverb-600/circuit.json"
BOARD = AMP / "three-board-layout/boards/Renegade_Reverb.kicad_pcb"
WET = SIM / "wet-resistor-part.json"
EXPRESSION = AMP / "expression-control/results/loaded-expression-audio.json"
GROUPS = {
    "Spring send": "C601 C602 C603 D601 D602 R601 R602 R603 R604 R605 RV601 U10",
    "Tank pickup and control": "C604 C605 C606 R606 R607 R608 R609 U11",
    "Wet mute and mix": "C607 D341 D603 D604 K3 R610 R611 R612 R613 R614 R615 R616 R617 R618 U12",
    "Local power and decoupling": "C610 C611 C612 C613 C614 C615 C616 C617 R619 R620",
    "Harness": "JR1 JR2 JR3 JR4 JR5 JR6",
    "Mounting": "H1 H2 H3 H4",
}
ACTIONS = {
    "R616": ("Replace 100 ohm with 560 ohm", "CB-332, CB-471"),
    "R609": ("Withhold the old panel-wiper resistor", "CB-450"),
    "R601": ("Carry the 1.37 megohm selection", "CB-334, CB-464"),
    "C606": ("Carry 1 uF for the control input. Confirm final wiring", "CB-450"),
    "U11": ("Carry dual amplifier for pickup recovery. Final use of second half is open", "CB-450"),
    "D341": ("Carry diode. Add two series resistors to its flyback path", "CB-329"),
    "K3": ("Carry relay. Measure contact time with revised coil circuit", "CB-326, CB-329"),
    "D603": ("Hold installed clamp for the hot combined-fault test", "CB-476"),
    "D604": ("Hold installed clamp for the hot combined-fault test", "CB-476"),
    "R618": ("Carry 1 megohm wet mixer feed", "CB-334, CB-336"),
    "R605": ("Hold exact fitted spring-send resistor", "600-ohm spring review"),
    "C603": ("Hold exact 2.2 uF nonpolar drive capacitor", "600-ohm spring review"),
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    circuit = json.loads(CIRCUIT.read_bytes())
    with (HERE/"current-parts.csv").open() as handle:
        board = {row["reference"]:row for row in csv.DictReader(handle) if row["board"] == "Reverb"}
    group = {ref:name for name, refs in GROUPS.items() for ref in refs.split()}
    assert len(board) == 55 and board.keys() == group.keys()
    board_hash = json.loads((HERE/"comparison.json").read_bytes())["source_sha256"][str(BOARD.relative_to(ROOT))]
    assert digest(BOARD) == board_hash
    offer_source = HERE / "r616-mainland.json"
    local, = json.loads(offer_source.read_bytes())["selected_mainland"]
    assert local["mpn"] == "FMP200JR-52-560R"
    wet = json.loads(WET.read_bytes())
    assert wet["resistor"] == "PR01000105600JA500"
    receipt = json.loads(EXPRESSION.read_bytes())
    assert len(receipt["runs"]) == 92 and receipt["native_adopted"] is False
    rows = []
    for ref, row in board.items():
        instances = [c for c in circuit["components"] if c["reference"] == ref and
                     (c["sheet"].startswith("07") or ref == "D341")]
        default_action = ("Carry saved part for this circuit job", "600-ohm spring circuit")
        if ref.startswith("JR"):
            default_action = ("No selected connector in this footprint register", "Harness register")
        if ref.startswith("H"):
            default_action = ("Mechanical hole", "Frozen board")
        action, why = ACTIONS.get(ref, default_action)
        if row["board_part"]:
            assert instances, ref
        selected = row["board_part"]
        if ref == "R601":
            selected = "MBB02070C1374FC100"
        if ref == "R616":
            selected = local["mpn"]
            why = "CB-332, CB-471 and CB-472"
        if ref in ("R609", "D603", "D604"):
            selected = ""
        assert (selected or "") == row["current_part"], ref
        rows.append(dict(reference=ref, function=group[ref], frozen_value=row["board_value"],
                         frozen_part=row["board_part"], proposed_purchase_part=selected or None, action=action,
                         basis=why, schematic_units=[dict(unit=c["unit"], sheet=c["sheet"], pins=c["pins"]) for c in instances]))
    fitted = [r for r in rows if r["frozen_part"]]
    proposed = [r for r in rows if r["proposed_purchase_part"]]
    assert len(fitted) == 43 and len(proposed) == 40
    sources = [BOARD, CIRCUIT, WET, EXPRESSION, SIM/"wet-resistor-trip.json", SIM/"spring-tube-send.json",
               SIM/"damped-reverb-trip.json", HERE.parent/"evidence/r601-current-rating.json"]
    record = dict(checkpoint="CB-476", hardware_verified=False, native_edited=False,
                  native_board_positions=len(rows), native_positions_with_part_field=len(fitted),
                  carried_or_revised_positions=len(proposed), held_existing_fits=["D603", "D604", "R609"],
                  scope="Single amplifier. Carry means circuit demand only. Store packs, stock on hand and buyer availability are separate.",
                  tank=circuit["tank"], r616_sourcing=dict(current_mainland_part=local["mpn"], current_sku=local["sku"],
                      current_mainland_source=local["catalog_url"], earlier_vishay_mpn="PR01000105600JA500", earlier_vishay_mainland_code=None,
                      exact_distributor_route="https://eu.mouser.com/en/ProductDetail/Vishay-BC-Components/PR01000105600JA500?qs=sGAEpiMZZMsPqMdJzcrNwpRGx1zmBpyu4Y0q33WXG6M%3D",
                      distributor_code="594-PR01000105600JA5", unit_available_for_checkout=None,
                      manufacturer="https://www.vishay.com/docs/28729/pr010203.pdf",
                      packaging_alternate="PR01000105600JR500", alternate_is_exact_mpn=False),
                  sources_sha256={str(p.relative_to(ROOT)):digest(p) for p in [*sources, offer_source, HERE/"wet-clamps.json"]}, rows=rows)
    (HERE/"reverb-selection-evidence.json").write_text(json.dumps(record, indent=2)+"\n")


if __name__ == "__main__":
    main()
