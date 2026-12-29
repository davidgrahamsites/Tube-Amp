"""Match the five native heater parts to the later two-winding test circuit."""
import csv
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
AMP = HERE.parents[1] / "whole-amp"
HD = HERE.parent / "heater-divider-rating"
PARTS = HERE / "current-parts.csv"


def result():
    layout = AMP / "three-board-layout"
    files = [layout / "boards/Renegade_PowerControl.kicad_pcb", HD / "contract.json", HD / "results/correction-screen.json",
             AMP / "tools/check_split_heater_envelope.py", AMP / "tools/check_preamp_restart.py",
             AMP / "simulation/preamp-restart.json", HERE.parent / "evidence/Yageo-MF0.pdf",
             layout / "power-sheets/heater_reference.kicad_sch"]
    with PARTS.open() as f:
        native = {r["reference"]: r for r in csv.DictReader(f) if r["board"] == "PowerControl"}
    expected = {"R506":"FMP200JR-52-220K", "R507":"FMP200JR-52-39K", "C505":"EGW2CM470G16OT",
                "R508":"MF0207FTE52-100R", "R509":"MF0207FTE52-100R"}
    assert all(native[ref]["board_part"] == native[ref]["schematic_part"] == part for ref,part in expected.items())
    native_parts = {ref: {key: native[ref][key] for key in ("board_value", "board_part", "schematic_value", "schematic_part")}
                    for ref in expected}
    split = files[3].read_text()
    restart = files[4].read_text()
    for model_line in ("R506 b_pre href 39k", "Ct_ref b_pre href 100n", "R507 href 0 39k", "C505 href 0 100n"):
        assert model_line in split
    for code in ("R506 pre href 39k", "Cupref pre href 100n", "C505 href 0 100n", "R507 href 0 39k", "2 * 39000 * 1.05"):
        assert code in restart
    saved = json.loads(files[2].read_bytes())["analytic"]
    assert sum(not f["passes"] for f in saved["faults"]) == 8
    assert json.loads(files[5].read_bytes())["checkpoint"] == "CB-348"
    # Linear steady-state divider at the HD-003 300 V engineering ceiling.
    half = 39000
    minimum = half*0.95
    divider = []
    for rt, rb in product((minimum, half*1.05), repeat=2):
        current = 300/(rt+rb)
        divider.append((current*rb, current**2*rt, current**2*rb))
    power = max(max(pt,pb) for _,pt,pb in divider)
    assert math.isclose(power, max(c['top_DC_W'] for c in saved['corners']))
    # On a 100-ohm artificial midpoint each resistor sees half the nominal heater voltage.
    pair = [8**2 * r1/(r1+r2)**2 for r1,r2 in product((98,102),repeat=2)]
    # A shared 220 kΩ divider with two 110 kΩ parts is still a shared heater.
    original = json.loads(files[1].read_bytes())
    lo=(1-original["initial_tolerance"])*(1-original["additional_resistance_drift_allocation"])
    hi=(1+original["initial_tolerance"])*(1+original["additional_resistance_drift_allocation"])
    legacy = [{"C505_short_max_per_leg_V":550*hi/(lo+hi),
               "C505_short_max_per_leg_W":550**2/(4*110000*lo),
               "single_leg_short_max_HREF_V":550*(39000*hi)/(110000*lo+39000*hi),
               "single_leg_open_settled_HREF_V":0, "R507_open_settled_HREF_V":550}]
    return {"scope":"CB-468 follow-up. Native purchasing reconciliation to HD-003, CB-231/232 and CB-348. The held three boards have not been changed.",
            "hardware_verified":False, "native_implemented":False, "old_shared_divider":legacy[0],
            "native_parts_from_current_parts_csv":native_parts,
            "model_reference_aliases":{"R506":"B_PRE to HREF, 39 kΩ", "R507":"HREF to GND, 39 kΩ",
                "C505":"HREF to GND, 100 nF", "Ct_ref / Cupref":"B_PRE to HREF, 100 nF"},
            "split_reference":{"supply_diagnostic_max_V":300,"normal_reference_V": [min(x[0] for x in divider),max(x[0] for x in divider)],
                "resistor_max_normal_W":power,"single_opposite_shunt_short_max_W":300**2/minimum,
                "bleed_nominal_ohm":2*half, "bleed_max_ohm":2*half*1.05,
                "time_constant_nominal_s":half/2*200e-9, "faults_from_HD003":saved["faults"]},
            "midpoint":{"copies_per_winding":2,"windings":2,"max_normal_W_at_8Vrms":max(pair),
                "other_leg_short_W_at_8Vrms":8**2/98,"other_leg_short_W_at_6p3Vrms":6.3**2/98,
                "MF0207_allowed_W_at_100C":0.6*55/85, "MF0207_allowed_W_at_125C":0.6*30/85,
                "initial_plus_TCR_25_to_125C_percent":100*((1.01)*(1+50e-6*100)-1)},
            "new_sourcing":{"Huaxing":{"part":"MF3WS-39KΩ±1%T","sku":"C714192","guangdong_pcs":780,"jiangsu_pcs":0,
                "minimum_pcs":10,"step_pcs":10,"page_generated_utc":"2026-12-04T18:06:00.606Z",
                "catalog":"https://item.szlcsc.com/754517.html",
                "maker_sheet":"https://atta.szlcsc.com/upload/public/pdf/source/20200731/C713882_AE8EB1102749D7E4FB4FB13DC898C429.pdf",
                "MF2W_and_MF3W_family_working_V":500,"power_W_at_70C":3,"power_W_at_100C":3*(125-100)/(125-70),"power_W_at_125C":0,
                "hold":"Sample only. Family approval sheet lists a 2 W standard/3WS small body in the geometry table. Confirm exact 3WS rating before acceptance; 125 °C curve permits zero dissipation. Normal 300 V load and single-short loads are different."},
                "KYET":{"part":"KP104J2J1006","sku":"C390130","guangdong_pcs":114850,"jiangsu_pcs":0,"minimum_pcs":10,"step_pcs":10,
                "page_generated_utc":"2026-12-04T18:06:07.517Z","catalog":"https://item.szlcsc.com/366163.html",
                "maker_sheet":"https://atta.szlcsc.com/upload/public/pdf/source/20250227/06E92D0CA51F15E2DB28F67AB654D332.pdf",
                "rated_V":630,"rated_operating_max_C":100,"pitch_mm":10,"lead_nominal_mm":0.6,"body_W_H_T_mm":[12,11,5.5],
                "hold":"Candidate from the already selected film family for other positions. Both heater positions still need tolerances, hot fit and circuit fault checks."}},
            "source_sha256":{str(p.relative_to(HERE.parents[2])):sha256(p.read_bytes()).hexdigest() for p in [*files,Path(__file__)]}}


if __name__ == "__main__":
    report=result()
    (HERE/"heater-reference-split.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print("Five native part identities, four divider model entries, eight held faults and the later discharge model agree.")
