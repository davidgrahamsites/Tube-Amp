"""Compare the clean preamp with and without a DC block ahead of all three controls."""
from hashlib import sha256
import json
from math import log10
from pathlib import Path
import sys

MODULE = Path(__file__).resolve().parents[1]
AMP = MODULE.parent
sys.path.insert(0, str(AMP / "tools"))
sys.path.insert(0, str(AMP.parent / "component-selection/current-build"))
from check_clean_volume_fault import BOARD, DECK, MODEL, check_native
from check_loaded_return_mix import change
import spice_runtime as sp

POINTS = (43.65, 82.41, 440, 1000, 5000, 10000)
SETTINGS = {"mid tone, quarter electrical volume": (.5, .5, .25),
            "full treble and bass, full volume": (1, 1, 1),
            "low treble and bass, full volume": (0, 0, 1)}


def circuit(controls, protected, rail):
    original = DECK.read_text().splitlines()
    first = original.index("XV1_1 CL_P1 CL_IN CL_K1 12AX7A")
    last = original.index("R43 CLEAN_OUT 0 10000000.0")
    deck = "\n".join(["Clean preamp, before and after the common DC block",
                      f'.include "{MODEL}"', f"Vs B_EARLY 0 {rail}",
                      "Vin CL_IN 0 DC 0 AC 1", *original[first:last+1],
                      # The selected dry SEND divider also loads C6.
                      "Rsend CLEAN_OUT div 9.9meg", "Rtap div 0 110.5k", ".end", ""])
    treble, bass, volume = controls
    settings = {"RV1A":250000*(1-treble),"RV1B":250000*treble,
                "RV2B":1000000*bass,"RV3A":1000000*(1-volume),"RV3B":1000000*volume}
    for name, value in settings.items():
        old, = (line for line in deck.splitlines() if line.startswith(name+" "))
        deck = change(deck, old, old.rsplit(" ",1)[0]+f" {max(0.01,value):.12g}")
    if protected:
        for name, dest, val in (("C2","CL_TREBLE_TOP","2.5e-10"),("R5","CL_TONE","100000.0")):
            deck = change(deck, f"{name} CL_P1 {dest} {val}", f"{name} tone_feed {dest} {val}")
        deck = change(deck, ".end", "Cblock CL_P1 tone_feed 680n\nRreturn tone_feed 0 10meg\n.end")
    return deck


def response(deck):
    sp.load(deck)
    try:
        sp.cmd("op")
        plate = float(sp.vector("v(cl_p1)")[-1])
        output = {}
        for hz in POINTS:
            sp.cmd(f"ac lin 1 {hz} {hz}")
            output[hz] = abs(complex(sp.vector("v(clean_out)")[-1]))
        return plate, output
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def main():
    check_native()
    basis_path = AMP.parent / "component-selection/current-build/clean-volume-fault-screen.json"
    basis = json.loads(basis_path.read_text())
    rail = max(basis["CB482_regulated_start_endpoints_early_V"].values())
    rows = []
    for name, fractions in SETTINGS.items():
        old_plate, old = response(circuit(fractions, False, rail))
        new_plate, new = response(circuit(fractions, True, rail))
        rows.append(dict(controls=name, electrical_fractions=fractions, plate_before_V=old_plate,
                         plate_after_V=new_plate, original_V_per_V=old, revised_V_per_V=new,
                         change_dB={hz:20*log10(new[hz]/old[hz]) for hz in POINTS}))
    sheet = AMP.parent / "component-selection/evidence/KYET-KP684J2J1502.txt"
    # Leakage is a sensitivity at the supplier's test resistance. The 100 V
    # insulation test alone cannot establish hot leakage at the amp voltage.
    insulation = 5000e6 / (.680*1.05)
    ceiling = basis["CB338_B_PRE_bounded_peak_V"]
    # Conservative: ignore R4 and all other parallel panel paths.
    isolated_feed = ceiling*10.5e6 / (insulation+10.5e6)
    case = basis["C2_separate_fault"]["envelope_voltage_tolerance_sensitivity"]
    parallel = 1/(1/case["RV3_ohm"]+1/(case["RV1_ohm"]+case["RV2_ohm"]+case["R6_ohm"])+1/10.5e6)
    c2_volume = ceiling*parallel/(case["R4_ohm"]+insulation+parallel)
    result = dict(checkpoint="CB-497", hardware_verified=False, rail_V=rail, receipt="audio voltage at CLEAN_OUT relative to the first tube grid",
                  source_sha256={str(p.relative_to(AMP.parents[1])):sha256(p.read_bytes()).hexdigest() for p in (BOARD, DECK, MODEL, sheet, basis_path)},
                  scope="Two operating 12AX7 stages. Fixed supply. The control fractions specify electrical resistance, not knob rotation. A 0.01 ohm contact represents the end stop. No new PCB or panel dimensions are assumed.",
                  outputs=rows, largest_sample_change_dB=max(abs(db) for row in rows for db in row["change_dB"].values()),
                  leakage_sensitivity=dict(cap_insulation_ohm=insulation, manufacturer_test_VDC=100, envelope_V=ceiling,
                          feed_V_at_10M_plus5pct=isolated_feed, C2_short_RV3_V_at_CB493_corner=c2_volume,
                          Rreturn_fault_max_W=ceiling**2/9.5e6,
                          limits="Steady state at an assumed linear leakage resistance derived from the 100 V insulation test. Verify leakage at working voltage and temperature. Original tone capacitor leakage, wiring contamination and fast displacement currents are excluded."))
    out = MODULE / "results/clean-tone-feed.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    for row in rows:
        print(row["controls"], {hz:round(db,3) for hz,db in row["change_dB"].items()})
    print(result["leakage_sensitivity"])


if __name__ == "__main__":
    main()
