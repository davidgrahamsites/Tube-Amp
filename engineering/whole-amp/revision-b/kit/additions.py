"""Count known off-drawing demands once. Separate unresolved assemblies and bench-only articles."""
import json

from inventory import ROOT, demand

CURRENT = ROOT.parents[1]/"component-selection"/"current-build"
CARRIER = "passive-return-trial-parts.json"
STUDY = [
    ("Panel", "J1", "CL1160A", 1, "Input", "Check the insulated sleeve and normal contact.", "harness.html"),
    ("Panel", "J2", "CL1200", 1, "Footswitch", "Keep separate from the expression port.", "harness.html"),
    ("Panel", "J5", "CL1130A", 1, "Speaker jack", "Check loaded current and switching. Keep the fixed tap sense separate.", "harness.html"),
    ("Panel", "S3", "0033.4032", 1, "Speaker tap selector", "Verify lug mapping. Do not change taps under load.", "harness.html"),
    ("Panel", "SW1 SW2", "FB15ANEP4-FA", 2, "Channel and reverb", "Check momentary action. Keep SW3 separate.", "harness.html"),
    ("Panel", "REVERB EXP", "NMJ6HCD2", 1, "Expression port", "Check jack support and the sleeve normal contact.", "spring.html"),
    ("Panel", "Knobs", "MAKP0437S", 10, "Front controls", "Confirm 6.4 mm bore, shaft reach and cap clearance.", "controls.html"),
    ("Output sockets", "R36", "MFR50SFTE52-1K5", 1, "1.5k grid stopper at V5 pin 5", "Match M-grid slot 2. Check the short insulated socket lead, grid return and heat.", "../../component-selection/current-build/current-parts.csv"),
    ("Output sockets", "R37", "MFR50SFTE52-1K5", 1, "1.5k grid stopper at V6 pin 5", "Match M-grid slot 4. Check the short insulated socket lead, grid return and heat.", "../../component-selection/current-build/current-parts.csv"),
    ("Tubes", "V5 V6", "EL34R-47MM", 2, "Retainers", "Check heat and removal path.", "cabinet.html"),
    ("Heaters", "Output midpoint", "MF0207FTE52-100R", 8, "Two 100 ohm arms", "Check the four-resistor network in each arm. Keep it separate from R508 through R515.", "heater.html"),
    ("Heaters", "Doubler capacitors", "LGY1C473MELC45", 2, "47,000 uF each", "Verify hot ripple, bypass timing, fault interruption and separate mounts.", "heater.html"),
    ("Heaters", "Converter", "THM 15-2412WI", 1, "Floating preamp heat", "Check actual trim range, input current, pin returns, isolation and startup.", "heater.html"),
    ("Auxiliary", "Two reservoirs", "ALS31A473KE040", 2, "47,000 uF each", "Verify ESR, terminal isolation, clamps and partitioning. Do not use heater cans here.", "cabinet.html"),
    ("Magnetics", "T1", "372JX", 1, "Hammond mains transformer", "Check winding identity before relying on line settings.", "harness.html"),
    ("Magnetics", "AUX", "VPT30-3330", 1, "Triad auxiliary transformer", "Verify duty and secondary configuration.", "harness.html"),
    ("Magnetics", "OT", "1650HA", 1, "Hammond output transformer", "Verify ratio, rating and feedback polarity.", "harness.html"),
    ("Power entry", "Inlet", "6100.3300", 1, "C14 trial", "Verify tab insulation, protective earth and approval.", "harness.html"),
    ("Power entry", "Fuse bodies", "0031.2308", 2, "120 V and 220 V holders", "Check rating, temperature and accessible parts with the cap removed.", "harness.html"),
    ("Power entry", "Fuse caps", "0031.2323", 2, "5 x 20 mm caps", "Check fit, retention and interlock before considering either fuse.", "harness.html"),
    ("Protection", "Supply", "LRS-50-24", 1, "24 V power", "Check safety enclosure, airflow, fit and contactor dropout.", "cabinet.html"),
]


def additions():
    rows = [demand(*line) for line in STUDY]
    f = json.loads((CURRENT/CARRIER).read_text())["one_stage_driver"]
    studies = f["mainland_rows"] + f["separate_import_rows"]
    assert len(studies) == len({r["part"] for r in studies}) == 19
    qty = {r["part"]:int(r["use"]) for r in studies}
    assert qty["C241J155J2SC000"] == 2 and qty["0805CG821J500NT"] == 3
    assert qty["TLV9152IDR"] == qty["TPA3128D2DAPR"] == 1
    for i, r in enumerate(studies, 1):
        if r["part"]=="0805CG152J500NT":
            assert qty[r["part"]]==1
            rows.append(demand("Return","Filter feedback","08055A152FAT2A",1,"1,500 pF, 50 V C0G, 1%, 0805",
                       "Grade for the selected tuning range. Verify effective value and drift.","return.html#filter"))
            continue
        if r["part"]=="0805CG821J500NT":
            rows.append(demand("Return","Filter shunt","08055A821FAT2A",1,"820 pF, 50 V C0G, 1%, 0805",
                       "Use the buffered reference. Grade separately from the two bypasses.","return.html#filter"))
            rows.append(demand("Return","Bypass",r["part"],2,"One 820 pF at each power end",
                       "Keep the two 5% RF bypass capacitors out of the timing positions.",
                       "../../component-selection/current-build/"+CARRIER))
            continue
        rows.append(demand("Return", "Carrier "+str(i), r["part"], qty[r["part"]],
                           r["item"], r["references"], "../../component-selection/current-build/"+CARRIER))
    return rows
