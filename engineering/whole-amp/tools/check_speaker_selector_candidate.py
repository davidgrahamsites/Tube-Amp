"""CB-456. Check the proposed S3 harness and size its closed contact."""
from hashlib import sha256
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET


AMP = Path(__file__).resolve().parents[1]
SIM = AMP / "simulation"
PARTS = AMP.parent / "component-selection"
MPN = "0033.4032"
CONTACT_OHM = 0.010  # SCHURTER specifies below 10 mΩ at 20 mV.
# Drawing page 3 gives 1=C, 2=B, 3=A, 5=common. Variant lettering is A=4, B=8, C=16.
THROWS = {4: 3, 8: 2, 16: 1}


def load(path):
    return json.loads(path.read_text())


def main():
    netlist = AMP / "reverb-600/review/grounding-native.xml"
    interface_file = SIM / "output-tap-interface.json"
    drive_file = SIM / "powered-output-selector.json"
    drawing = SIM / "speaker-selector-wiring.svg"
    interface = load(interface_file)
    drive = load(drive_file)
    assert interface["netlist_sha256"] == sha256(netlist.read_bytes()).hexdigest()
    assert drive["checkpoint"] == "CB-371" and drive["frequency_Hz"] == 1000
    simulated = {row["tap_ohm"]: row["speaker"] for row in drive["rows"]}
    assert len(drive["rows"]) == 3 and simulated.keys() == THROWS.keys()

    coverage = next(row for row in load(PARTS / "coverage.json") if row["id"] == "P045")
    candidate = next(row for row in load(PARTS / "candidate-register.json") if row["mpn"] == MPN)
    assert coverage["refs"] == ["S3"] and MPN in coverage["candidate_mpns"]
    assert not coverage.get("selected_mpn") and "P045" in candidate["coverage_ids"]
    nets = {f"{pin.get('ref')}.{pin.get('pin')}": net.get("name")
            for net in ET.parse(netlist).findall("nets/net") for pin in net.findall("node")}
    figure = ET.parse(drawing)
    paths = [(f"tap-{tap}", f"{tap}_ohm", str(lug)) for tap, lug in THROWS.items()]
    paths += [("speaker-tip", "speaker", "5"), ("common", "common", None)]
    wiring = []
    for drawing_id, key, lug in paths:
        symbol = figure.find(f".//*[@id='{drawing_id}']")
        native = interface["pins"][key]
        shown_pins = symbol.attrib["data-pins"].split()
        # JOT1 is the harness connector. It does not appear on the wiring detail.
        assert set(shown_pins) == {pin for pin in native["pins"] if not pin.startswith("JOT1.")}
        assert all(nets[pin] == native["net"] for pin in native["pins"])
        assert symbol.get("data-lug") == lug
        wiring.append({"path": key, "native_pins": native["pins"], "schurter_lug": lug})
    assert len({nets[f"T2.{tap}"] for tap in THROWS}) == 3
    assert nets["R31.1"] == nets["T2.4"] and nets["S3.3"] == nets["J5.T"]

    results = []
    for tap in THROWS:
        speaker = simulated[tap]
        amps = math.sqrt(25 / tap)
        simulated_rms = math.sqrt(speaker["total_real_W"] / tap)
        assert math.isclose(speaker["load_Apk"] * tap, speaker["speaker_Vpk"], rel_tol=1e-6)
        assert 0 < simulated_rms <= speaker["load_Apk"]
        results.append({"tap_ohm": tap, "nominal_25W_A_rms": amps,
                        "contact_drop_at_10mohm_V_rms": amps * CONTACT_OHM,
                        "contact_loss_at_10mohm_W": amps**2 * CONTACT_OHM,
                        "cb371_total_load_W": speaker["total_real_W"],
                        "cb371_A_rms": simulated_rms, "cb371_A_peak": speaker["load_Apk"]})
    result = {
        "checkpoint": "CB-456", "part": MPN, "hardware_verified": False,
        "coverage": coverage["status"], "wiring": wiring,
        "published_contact_resistance_ohm_less_than": CONTACT_OHM,
        "published_contact_resistance_test_mV": 20, "rated_cycles_without_load": 300,
        "rated_current_AC": {"IEC_250V_50Hz_A": 6.3, "UL_CSA_250V_60Hz_A": 10},
        "transition_sequence_and_duration": None, "sample_observations": None,
        "contact_screen": results, "drive_mains_V": drive["mains_V"],
        "drive_frequency_Hz": drive["frequency_Hz"],
        "assumptions": "Matched resistors. 25 W at each impedance is a current-sizing case. CB-371 used one common input. Contact loss uses one closed contact at 10 mΩ. Hot contact, harness and overdrive require measurement.",
        "source_sha256": {path.name: sha256(path.read_bytes()).hexdigest()
                          for path in (netlist, interface_file, drive_file, drawing)}
    }
    destination = SIM / "speaker-selector-candidate.json"
    destination.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(f"{len(wiring)} native paths, {len(results)} matched loads, candidate {MPN}: {destination.name}")


if __name__ == "__main__":
    main()
