"""Recheck CB-325 topology, CB-359 protection assumptions and tested line points."""
from collections import Counter
from hashlib import sha256
import json
import sys

from native_checks import WHOLE, OUT

SIM = WHOLE / "simulation"
sys.path.insert(0, str(WHOLE / "tools"))
import check_selector_part as switch

SOURCES = [SIM / (key + ".json") for key in (
    "mains-selector-part", "inlet-fault-coordination", "control-supply-total",
    "hot-feedback-envelope", "parallel-reservoir-start")]
SOURCES.extend([WHOLE / "tools" / name for name in ("check_selector_part.py", "check_mains_selector.py")])


def topology(record):
    normal, faults = {}, []
    for pos, line in zip(switch.TYPES[:2], (120, 220), strict=True):
        states = [pos] * len(switch.CONTACTS)
        path = switch.assembly(states)
        normal[str(line)] = path
        assert switch.classify(path, line) == "nominal winding and fuse paths"
        for pole in range(7):
            for altered in switch.TYPES:
                if altered == pos:
                    continue
                trial = states.copy()
                trial[pole] = altered
                path = switch.assembly(trial)
                faults.append(dict(setting_V=line, pole=pole+1, injected=altered,
                                   outcome=switch.classify(path, line), **path))
    verify = json.loads(json.dumps([normal, faults]))
    assert verify == [record["normal"], record["single_contact_states"]]
    assert len(faults) == 42
    assert not any(case["fuses"]["conducts_with_no_cartridge"] for case in faults)
    return normal, dict(Counter(case["outcome"] for case in faults))


def main():
    selector, fuses, budget, feedback, cold = [json.loads(p.read_text()) for p in SOURCES[:5]]
    normal, counts = topology(selector)
    high = round(220 * 1.07, 3)
    rows = []
    for rated, hz, points in [(120, 60, [108, 120, 132]), (220, 50, [198, 220, high, 242])]:
        path = normal[str(rated)]
        for v in points:
            # Ratios to the design voltage of each selected winding combination.
            rows.append(dict(mains_V=v, selector_V=rated, Hz=hz,
                        selected_primary_ratios=[v/path[k]["effective_primary_V"] for k in ("T1","T2")],
                        CB370=any(c["mains_V"] == v for c in feedback["rows"]),
                        CB481=any(c["mains_V"] == v for c in cold["rows"])))
    assert [r["mains_V"] for r in rows if not (r["CB370"] and r["CB481"])] == [235.4]
    screen = []
    for item in fuses["rows"]:
        for entry in item["opening"]:
            assert abs(entry["multiple"] * item["rated_A"] - entry["current_A"]) < 1e-8
        row = next(x for x in item["opening"] if x["multiple"] == 4)
        screen.append(dict(selector_V=item["selector_V"], rated_A=item["rated_A"],
                      constant_current_at_4x_A=row["current_A"], opening_limit_s=row["maximum_opening_s"],
                      earlier_scaled_pulse_margin_A2s=item["scaled_230V_shape_margin_A2s"]))
    remaining = {}
    for entry in budget["budgets"]:
        if entry["thermal_fraction"] == .5 and entry["additional_fraction"] == .8:
            watts = entry["budget_W"] - budget["maximum_W"]
            assert abs(watts-entry["remaining_W"]) < 1e-8
            remaining[entry["part"]] = watts
    result = dict(hardware_verified=False, source_sha256={p.name:sha256(p.read_bytes()).hexdigest()
                  for p in SOURCES}, selector=selector["part"], matched_normal_states=len(normal),
                  matched_injected_states=sum(counts.values()), counts=counts, line_points=rows,
                  control_allocated_W=budget["maximum_W"], remaining_W=remaining, fuse_screen=screen,
                  limits="Static winding and contact comparison only. CB-325 uses the earlier RS-35 load example. The CB-339 loads and CB-359 fuse assumptions do not cover the complete revised system. Ratios do not predict saturation or fault clearing. No dynamic run at 235.4 V.")
    (OUT/"mains.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(counts, remaining, rows[-2])


if __name__ == "__main__":
    main()
