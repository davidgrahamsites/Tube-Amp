"""Calculate FB-511 control supply loads. Preserve upstream receipts and failed controls."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "evidence/power.json"


def read(name):
    return json.loads((HERE / name).read_text())


def costs():
    pair = read("../evidence/duplex.json")["limits"]
    guard = read("../guard/evidence/guard.json")
    ride = read("evidence/ride.json")
    reset = read("../evidence/reset.json")
    receiver = read("../../../independent/expiry/evidence/summary.json")["power"]["4700"]
    backup = read("../../../breaker/evidence/summary.json")["budget"]
    sense = pair["pair_sense_mA"]
    third = {k: v["source_mA"] for k, v in guard["pickups"]["rails"].items()}
    one = pair["bank_estimate_mA"] + ride["bounds"]["held_addition_per_bank_mA"] + ride["rearm"]["added_held_load_mA"]
    loads = dict(duplex_mA=2 * pair["each_bank_allowance_mA"], guard_mA=guard["upgrade"]["allowed_mA"],
                 logic_mA=ride["reservoir"]["additional_pair_24V_mA"])
    assert loads == dict(duplex_mA=70, guard_mA=45, logic_mA=42)
    assert one < 35 and guard["upgrade"]["total_mA"] < 45
    assert receiver["after_receiver_logic_W"] > 0 and backup["branch_input_A"] == .015
    loads.update(receiver_mA=15, backup_mA=1000 * backup["branch_input_A"],
                 direct_mA=sense["raw"] + third["raw"],
                 derived_mA=sense["logic"] + sense["ref"] + third["logic"] + third["reference"])
    other = reset["sense_pair_mA"] + reset["reset_low_pair_mA"] + ride["bounds"]["sense_pair_mA"] + third["control"]
    return dict(charged_mA=loads, envelope_mA=sum(loads.values()), each_monitor_mA=one,
                guard_estimate_mA=guard["upgrade"]["total_mA"], incoming_5V_separate_mA=other,
                receiver_remaining_W=receiver["after_receiver_logic_W"], extra_gate_example_mA=15)


def regulator(current, r, output, floor, tol=.01):
    # Reserve 1 mA at the input for regulator overhead. Treat it all as heat.
    lo, hi = r * (1 - tol), r * (1 + tol)
    overhead = .001
    at_peak = min(current, (26.4 - output) / (2 * lo))
    assert at_peak > overhead
    heat = at_peak * (26.4 - output - at_peak * lo) + overhead * output
    direct = current * (26.4 - output) + overhead * output
    pre = 18.508106 - 1 - current * (hi + .1)
    end = pre - (current * 150 + .5) / 4.7
    return dict(ohm=r, input_A=current, tolerance=tol, resistor_W=current**2 * hi,
                initial_W=26.4**2 / lo, peak_ldo_W=heat, direct_C=85 + 66.2 * direct,
                junction_C=85 + 66.2 * heat, ambient_limit_C=125 - 66.2 * heat,
                initial_V=pre, after_150us_V=end, min_V=floor, remaining_V=end - floor,
                effective_uF_needed=(150 * current + .5) / (pre - floor))


def solve():
    base = read("../../../../../evidence/control-24.json")
    states = next(s["states"] for s in base["scenarios"] if s["name"] == "input allowance")
    assert len(states) == 6 and all(s["inside"] and abs(s["isolated_W"] / s["V"] - .2) < 1e-9 for s in states)
    budget = costs()
    fixed = budget["envelope_mA"] / 1000
    added = fixed + budget["extra_gate_example_mA"] / 1000
    old = base["available_W"], base["available_A"]
    new = 76.8 * .5 * .8, 3.2 * .5 * .8
    parts = [regulator(.035, 309, 3.234, 5), regulator(.045, 237, 3.234, 5),
             regulator(.021, 511, 4.9, 5.5)]
    def rate(s, extra, limits):
        amp = s["total_A"] + extra
        watts = amp * s["V"]
        return dict(A=amp, W=watts, spare_A=limits[1]-amp, spare_W=limits[0]-watts,
                    inside=amp <= limits[1] and watts <= limits[0])

    def empty(s, resistors):
        peak = s["V"] / .99 * sum(n / r for n, r in zip([2,1,2], resistors))
        return dict(rate(s, added - .157 + peak, new), capacitor_A=peak)

    rows = []
    for s in states:
        assert abs(s["total_W"] - s["V"] * s["total_A"]) < 1e-8
        rows.append(dict(V=s["V"], contactors=s["contactors"], base_W=s["total_W"],
                         held_only=rate(s, .157, old), prior_supply=rate(s, fixed, old),
                         new_supply=rate(s, fixed, new), third_drive=rate(s, added, new),
                         ideal_conversion_prior=rate(s, fixed-.157+(.115*3.3+.04*5)/s["V"], old),
                         initial_trial=empty(s, [300, 237, 470]), revised_trial=empty(s, [p["ohm"] for p in parts])))
    fail = regulator(.045, 237, 3.234, 5, .05)
    assert fail["remaining_V"] < 0 and all(p["remaining_V"] > 0 and p["junction_C"] < 125 for p in parts)
    assert parts[1]["ambient_limit_C"] < 90 and parts[1]["direct_C"] > 125
    misses = {k: sum(not r[k]["inside"] for r in rows) for k in rows[0] if isinstance(rows[0][k], dict)}
    assert misses["prior_supply"] and misses["ideal_conversion_prior"] and misses["initial_trial"]
    assert misses["third_drive"] == misses["revised_trial"] == 0
    return dict(task="FB-511", hardware_verified=False, planning_limits_W_A=[old, new],
                budget=budget, misses=misses, states=rows, branches=parts,
                guard_five_percent=fail, bank_input_W_at_24p92=24.92*.157,
                combined_resistor_W=sum(n*p["resistor_W"] for n,p in zip([2,1,2], parts)),
                initial_bank_A_at_26p4=26.4/.99*(2/309+1/237+2/511))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--save", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = solve()
    data = json.dumps(result, indent=2) + "\n"
    if args.save:
        OUT.write_text(data)
    elif OUT.read_text() != data:
        raise SystemExit("Power result differs. Check upstream load changes.")
    print(result["budget"], result["misses"])
    print(result["branches"], result["combined_resistor_W"], result["initial_bank_A_at_26p4"])
    for row in result["states"]:
        print(*(round(row[k],4) for k in ("V","contactors","base_W")),
              *(round(row[k]["W"],5) for k in ("prior_supply","third_drive","initial_trial","revised_trial")))
    print(result["states"][-1])

