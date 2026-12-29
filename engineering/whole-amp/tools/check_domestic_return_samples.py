"""Compare two catalog windings at the saved effects-return mixer load."""
from pathlib import Path
import json
import math

from check_return_output_feedback import loaded_winding_drive

SIM = Path(__file__).resolve().parents[1] / "simulation"
BUDGET_W = 15 * (56.58 - 19 - 4 - 1 - 1.548) / 1000
SCENARIOS = (
    ("MATR0206_half", math.sqrt(2000 / 8), 172.5, 0.50),
    ("MATR0206_full", math.sqrt(8000 / 8), 345.0, 0.50),
    ("AL_AT31_at_high_DCR_limit_ideal_low_copper", 25.0, 495.0, 0.0),
)
window = json.loads((SIM / "transformer-return-window.json").read_text())


def demand(model, load, target_vpk, copper_scale, leakage_uh, winding_h):
    _, ratio, high_r, low_r = model
    drive, power, current, emf = loaded_winding_drive(
        load["Hz"], target_vpk, complex(*load["transfer"]), complex(*load["admittance_S"]),
        ratio, high_r * copper_scale, low_r * copper_scale, winding_h, leakage_uh * 1e-6,
    )
    return dict(drive_Vpk=abs(drive), real_W=float(power), winding_Apk=abs(current),
                induced_Vrms=abs(emf) / math.sqrt(2))


def min_bass_inductance(model, load, target, scale, leakage):
    low, high = 0.0001, 1.0
    for _ in range(50):
        middle = (high + low) / 2
        result = demand(model, load, target, scale, leakage, middle)
        if result["real_W"] <= BUDGET_W and result["drive_Vpk"] <= 15:
            high = middle
        else:
            low = middle
    return high


def main():
    rows = []
    for model in SCENARIOS:
        factory_limit = model[0].startswith("AL_")
        for scale in ((1.0,) if factory_limit else (1.0, 1.25)):
            for state in ("active", "muted"):
                loads = {r["Hz"]: r for r in window["loads"] if r["state"] == state}
                targets = {r["Hz"]: r["receiver_Vpk"] for r in window["strong_sines"] if r["state"] == state}
                for leakage in (0, 10, 50):
                    minimum_h = min_bass_inductance(model, loads[20], targets[20][1], scale, leakage)
                    # The AL catalog test is at 100 Hz, 0.6 V on the high winding.
                    # This extrapolation is only a sensitivity check.
                    assumed_h = 22 / model[1]**2 if factory_limit else 0.100
                    cases = {}
                    for hz, target in [(20, targets[20][1]), (1000, targets[1000][1]),
                                       (15000, 134.0424113), (20000, targets[20000][1])]:
                        cases[str(hz)] = demand(model, loads[hz], target, scale, leakage, assumed_h)
                    cases["20000_lower_target"] = demand(
                        model, loads[20000], targets[20000][0], scale, leakage, assumed_h)
                    rows.append(dict(model=model[0], ratio=model[1], high_r_ohm=model[2],
                                     low_r_ohm=model[3], copper_multiplier=scale, wet=state,
                                     leakage_low_uH=leakage, assumed_low_H=assumed_h,
                                     minimum_low_H_lossless_at_20Hz=minimum_h, demand=cases))
    receipt = dict(hardware_verified=False, comparison_budget_W=BUDGET_W,
                   supply_basis="Conservative CB-394 comparison, 15 V. CB-395 checked higher supply loads.",
                   scope="Required bridge output with ideal drive correction. Iron loss, distributed capacitance, actual filter response and cabinet fit are unmeasured. 15 kHz target is illustrative.",
                   input="transformer-return-window.json", rows=rows)
    (SIM / "domestic-return-samples.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
