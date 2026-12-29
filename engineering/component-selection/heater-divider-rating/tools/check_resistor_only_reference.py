"""Compare resistive preamp heater elevation networks for a single failed resistor."""
from hashlib import sha256
import json
from pathlib import Path

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[2]
OUT = MOD / "results/resistor-only-reference.json"
BASE = MOD / "correction-contract.json"
PREVIOUS = MOD / "results/correction-screen.json"
COMBINED = ROOT / "engineering/whole-amp/tools/check_combined_amp_heaters.py"
TUBES = MOD / "sources/tube-limits.json"
HEATER = 12.6
STOCK = ROOT / "engineering/component-selection/current-build/retail-packs.json"


def parallel(a, b):
    return 1 / (1/a + 1/b)


def arm_resistance(branch_lengths, component_ohm):
    return 1 / sum(1/(size*component_ohm) for size in branch_lengths)


def resistor_stress(arms, component, tol, rail, leakage):
    """Maximize one resistor's power in either arm with the remaining resistors at adverse corners."""
    low, high = component*(1-tol), component*(1+tol)
    results = []
    for i, arm in enumerate(arms):
        opposite = arm_resistance(arms[1-i], low)
        for size in set(arm):
            neighbors = list(arm)
            neighbors.remove(size)
            same_side = arm_resistance(neighbors, high)
            rth = parallel(same_side, opposite)
            vth = rth * (rail/opposite + leakage)
            mate = (size-1)*low
            # After reducing the other branches, P = Vth² r / (Rth + mate + r)².
            resistor = min(high, max(low, rth+mate))
            current = vth/(rth+mate+resistor)
            results.append({"W": current**2*resistor, "V_at_max_power": current*resistor,
                            "max_V_on_same_position": vth*high/(rth+mate+high),
                            "A": current, "resistance_ohm": resistor, "resistors_left_in_string": size,
                            "arm": "affected" if i==0 else "opposite", "positive_leakage_magnitude_A": leakage})
    return {"max_W_case": max(results, key=lambda x:x["W"]),
            "max_V_on_any_surviving_element": max(x["max_V_on_same_position"] for x in results)}


def screen(state, branches, healthy, component, t, spec, cathode):
    rail = spec["preamp_ceiling_V"]
    leakage = spec["total_leakage_budget_A"]
    limit = spec["preamp_hk_limit_V"]
    mid_t = spec["midpoint_total_tolerance"]
    mid_r = spec["midpoint_R_ohm"]*(1+mid_t)
    arms = (branches, healthy)
    lo, hi = sorted(arm_resistance(a, component) for a in arms)
    # Which arm fails may be reflected about the midpoint. Worst divider fraction and
    # maximum source resistance are bounded independently, so the combined result is conservative.
    fraction = hi*(1+t)/(hi*(1+t)+lo*(1-t))
    resistance = parallel(hi,lo)*(1+t) + mid_r
    leak_V = leakage*resistance
    endpoint = HEATER*(1+mid_t)/2
    base_voltage = rail*fraction + leak_V
    margin = limit-(base_voltage+endpoint)
    grounded_path = cathode + mid_r + max(arm_resistance(arm,component)*(1+t) for arm in arms)
    current_budget = max(margin,0)/resistance
    return dict(state=state, nominal_affected_arm_ohm=arm_resistance(branches,component),
                worst_fraction_of_rail=fraction, stiff_rail_HREF_path_plus_midpoint_bound_ohm=resistance,
                max_leakage_shift_V=leak_V, heater_endpoint_nominal_centered_V=HEATER/2,
                heater_endpoint_with_2pct_midpoint_V=endpoint, hk_bound_V=base_voltage+endpoint,
                hk_margin_V=margin, passes_static_voltage=margin>=0,
                hk_at_illustrative_5pct_high_heater_V=base_voltage+endpoint*1.05,
                max_heater_span_for_this_hk_screen_only_V=2*(limit-base_voltage)/(1+mid_t),
                live_DR_CF_heater_cathode_return_ohm=resistance+cathode,
                unpowered_DR_CF_return_bound_ohm=grounded_path,
                passes_return_limit=grounded_path<=spec["preamp_reference_R_limit_ohm"],
                single_resistor_stress=resistor_stress(arms,component,t,rail,leakage),
                remaining_C_times_relative_slew_A=current_budget,
                remaining_C_times_rail_slew_for_grounded_parasitic_A=current_budget/fraction,
                nominal_rail_divider_current_A=rail/sum(arm_resistance(arm,component) for arm in arms))


def evaluate(strings, component, tolerances, spec, cathode):
    healthy = (2,)*strings
    states = {"normal":healthy, "one_open":healthy[:-1], "one_short":(1,)+healthy[1:]}
    rail = spec["preamp_ceiling_V"]
    arm = arm_resistance(healthy,component)
    cases = [{"resistor_total_tolerance":tol,
              "states":[screen(k,v,healthy,component,tol,spec,cathode) for k,v in states.items()]}
             for tol in tolerances]
    return {"parallel_strings_per_arm":strings,"series_resistors_per_string":2,"resistor_ohm":component,
            "total_resistors":4*strings,"nominal_arm_ohm":arm,"intentional_capacitors":0,
            "nominal_healthy_draw_A":rail/(2*arm),"nominal_healthy_total_heat_W":rail**2/(2*arm),
            "nominal_individual_heat_W":(rail/4)**2/component,"cases":cases}


def cold_fixture(candidate):
    """Standalone divider only, with an optional voltmeter across its lower arm."""
    supply = 3.0
    meter = 10e6
    arm = candidate["nominal_arm_ohm"]
    states = {row["state"]: row["nominal_affected_arm_ohm"] for row in candidate["cases"][0]["states"]}
    connections = [("normal", arm, arm)]
    for fault in ("one_open", "one_short"):
        connections.extend([("upper_" + fault, states[fault], arm),
                            ("lower_" + fault, arm, states[fault])])
    readings = []
    for label, upper, lower in connections:
        metered_lower = parallel(lower, meter)
        readings.append({"configuration": label, "upper_ohm": upper, "lower_ohm": lower,
                         "unloaded_href_V": supply * lower / (upper + lower),
                         "metered_href_V": supply * metered_lower / (upper + metered_lower)})
    return {"source_V": supply, "dc_meter_input_ohm": meter, "measure": "HREF relative to source negative",
            "basis": "Separate passive divider, nominal resistors, no heater supply, tubes or intentional leakage.",
            "expected_readings": readings, "measurements": []}


def main():
    contract=json.loads(BASE.read_text())
    original=json.loads(PREVIOUS.read_text())["analytic"]
    spec=contract["candidate"]
    cathode=sum(r for _,r in contract["cathode_return_paths"]["DR_CF"])*(1+spec["cathode_resistor_total_tolerance"])
    assert cathode==105000. and spec["preamp_ceiling_V"]==300.
    assert "abs(V({node},href))+6.3" in COMBINED.read_text()
    five = evaluate(5,82000.,(.03,.05),spec,cathode)
    six = evaluate(6,100000.,(.05,),spec,cathode)
    stock = next(r for r in json.loads(STOCK.read_text())["rows"] if r["mpn"]=="MFR50SFTE52-100K")
    six["candidate_part"] = {"mpn":stock["mpn"],"sku":stock["code"],"catalog_url":stock["source_url"],
                            "installed_release":False,
                            "basis":"Existing mainland board-parts listing for the same 100 kΩ part. Prototype qualification still requires exact hot rating and mounting. No order generated."}
    scenarios = [*five["cases"],*six["cases"]]
    oldR=spec["divider_R_ohm"]
    old_midpoint=HEATER*(1+spec["midpoint_total_tolerance"])/2
    original_same_dc=original["worst_hk_V"]-original["heater_endpoint_peak_V"]+old_midpoint
    assert scenarios[0]["states"][1]["hk_margin_V"]>0>scenarios[1]["states"][1]["hk_margin_V"]
    assert all(s["passes_static_voltage"] for s in six["cases"][0]["states"])
    for row in scenarios:
        assert all(r["passes_return_limit"] for r in row["states"])
    assert len(original["faults"])==8 and not any(r["passes"] for r in original["faults"])
    data={"scope":"Preamp heater-reference DC fault and small common-mode displacement-current screen. The isolated ECC83S heater uses 12.6 V DC in the complete-amp trial. The EL34 heater remains on a separately ground-referenced AC winding. One failure at a time.",
          "hardware_verified":False,"native_implemented":False,
          "candidates":{"five_string_82k":five,"preferred_six_string_100k":six},
          "six_string_low_voltage_fixture":cold_fixture(six),
          "electrical_limits":{"B_PRE_ceiling_V":spec["preamp_ceiling_V"],"ECC83S_hk_max_V":spec["preamp_hk_limit_V"],"ECC83S_return_max_ohm":spec["preamp_reference_R_limit_ohm"],
                               "EL34_hk_max_V":spec["output_hk_limit_V"],"EL34_return_max_ohm":spec["output_reference_R_limit_ohm"],
                               "DC_heater_nominal_V":HEATER,"midpoint_resistors_nominal_ohm":spec["midpoint_R_ohm"],"midpoint_total_tolerance":spec["midpoint_total_tolerance"],
                               "leakage_allowance_A":spec["total_leakage_budget_A"],"DR_CF_cold_R22_upper_ohm":cathode},
          "original_comparison":{"top_and_bottom_resistor_ohm":oldR,"capacitor_across_each_F":spec["divider_C_F"],
                                 "nominal_rail_draw_A":spec["preamp_ceiling_V"]/(2*oldR),
                                 "normal_power_each_at_300V_nominal_W":(spec["preamp_ceiling_V"]/2)**2/oldR,
                                 "upper_bound_single_other_leg_short_W":spec["preamp_ceiling_V"]**2/(oldR*(1-spec["divider_R_total_tolerance"])),
                                 "HD003_healthy_hk_bound_at_8Vrms_V":original["worst_hk_V"],
                                 "healthy_same_12p6V_DC_w_2pct_midpoint_hk_bound_V":original_same_dc,
                                 "eight_original_faults_8Vrms_screen":original["faults"],
                                 "explanation":"The original R/C divider used ±5% resistor and ±10% capacitor allowances. Each R open/short or C short can force HREF to a rail in steady operation. Either C open loses balanced fast-edge tracking. The eight published 305.77 V values are failed envelope bounds. The 12.6 V DC conversion above only changes the terminal offset in the original intact-network bound."},
          "assumptions":["All actual drawing tolerances, initial error, temperature and aging fit inside the stated ±3% or ±5% total error on each resistor. Reference leakage is bounded at 10 µA. All resistor terminals and wires except the one resistor under test remain intact.",
                         "The cold cathode lies between ground and the instantaneous 0–300 V B_PRE. No cathode retains charge above a falling rail. HREF is referenced to the heater electrical midpoint; two 100 Ω resistors at ±2% give a worst 51% fraction of the measured span. The supply span itself is nominal. An additional +5% illustrative span adds 0.3213 V to every bound and is not a qualified converter tolerance. Heater operating voltage has its own tube limits.",
                         "With B_PRE high impedance, the divider's lower arm is the only ground path; conservatively allow the fault in that arm and add 102 Ω plus cold DR_CF's 105 kΩ return. With a stiff supply use the two arms in parallel."],
          "dynamic_interpretation":{"basis":"For one lumped common-mode capacitance, the lag about the ideal resistor-divider voltage is bounded by Rsource × C × max|d(Vaggressor − Videal)/dt| after an initially tracked state and fixed resistance configuration. Rsource includes an intentionally conservative 102 Ω terminal allowance. If the capacitance is only to stationary ground, max|dVideal/dt| ≤ worst_fraction × max|dB_PRE/dt|. The tabulated C × slew limits have units of amperes. For multiple coupling paths, sum the absolute displacement currents. These allowances are the voltage margin remaining after the steady leakage budget.",
                                    "limits":"Winding and converter capacitance, heater-to-chassis/harness capacitance, rail/primary slew, stored voltage at switching and output ripple are unmeasured. An ideal step has no finite slew bound. The small-signal inequality cannot certify a fault impulse, a floating return conductor, loss of midpoint wiring, simultaneous failures, noise or hum."},
          "limits":"These fault rows cover one element open or short inside a string. A shared termination, whole-arm short or common HREF connection opening can defeat all parallel paths. Check exact mounting, working voltage, temperature derating, creepage, loading of the preamp supply and actual behavior during power transitions.",
          "source_sha256":{str(f.relative_to(ROOT)):sha256(f.read_bytes()).hexdigest() for f in (BASE,PREVIOUS,COMBINED,TUBES,STOCK)}}
    OUT.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    for cases in scenarios:
        print(cases["resistor_total_tolerance"],[(r["state"],round(r["hk_bound_V"],3),round(r["single_resistor_stress"]["max_W_case"]["W"],4)) for r in cases["states"]])


if __name__=="__main__":
    main()
