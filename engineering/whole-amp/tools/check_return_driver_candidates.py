"""Find the switch resistance and idle-current limits for the two 15 V driver candidates."""
import json
from hashlib import sha256
from math import pi

from check_1608a_return_drive import HIGH_R, LOW_R, RATIO, SIM
from check_return_bridge_waveform import FILTER_C
from check_return_output_feedback import loaded_winding_drive

TI = "https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf"
HEROIC = "https://www.heroic.com.cn/public/uploads/file/20251226/1766740319750344.pdf"


SCOPE = (
    "Upper native sine targets, same load and 10 uH + 680 nF per filter leg. "
    "10 mA for the HT337B is a sensitivity taken from a published 24 V example. "
    "18.5 mA is the existing TI interpolation. "
    "Switch-resistance ceilings are loss allocations before omitted iron and switching loss. "
    "Negative allowance means no nonnegative resistance can meet that trial. "
    "Actual gain, hot parameters, input loading and switching behavior must be checked."
)

RAIL_V = 15.0
REFERENCE_SWITCH_OHM = 0.09


def compare_tone(case, tone, port, front_current, allocation):
    hz = tone["Hz"]
    scale = case["copper_scale"]
    leakage_uH = case["leakage_low_uH"]
    jw = 2j * pi * hz
    drive, watts, winding_current, emf = loaded_winding_drive(
        hz, tone["upper_target_Vpk"], complex(*port["transfer"]), complex(*port["admittance_S"]),
        RATIO, HIGH_R * scale, LOW_R * scale, case["assumed_low_magnetizing_H"], leakage_uH / 1e6,
    )
    assert abs(watts - tone["modeled_power_W"]) < 1e-10
    winding_voltage = emf + (LOW_R * scale + jw * leakage_uH / 1e6) * winding_current
    bridge_current = winding_current + jw * FILTER_C / 2 * winding_voltage

    def switch_limit(idle_current):
        # Two conducting switches dissipate R times the square of the sine peak current.
        allowed_drive_W = RAIL_V * (allocation - front_current - idle_current)
        return REFERENCE_SWITCH_OHM + (allowed_drive_W - watts) / abs(bridge_current)**2

    limit_at_10mA = switch_limit(.010)
    recovered_W = watts + (limit_at_10mA - REFERENCE_SWITCH_OHM) * abs(bridge_current)**2
    assert abs(recovered_W + RAIL_V * (.010 + front_current - allocation)) < 1e-8
    return dict(
        state=case["state"], Hz=hz, leakage_low_uH=leakage_uH, copper_scale=scale,
        magnetizing_basis=case["magnetizing_basis"], bridge_Vpk=abs(drive), bridge_Apk=abs(bridge_current),
        low_winding_Apk=abs(winding_current), input_at_20dB_Vpk=abs(drive) / 10,
        input_at_28dB_Vpk=abs(drive) / 10**1.4, raw_drive_W=watts,
        idle_plus_omitted_loss_limit_A_at_90mohm=allocation - front_current - watts / RAIL_V,
        allowed_per_switch_ohm_at_10mA=limit_at_10mA, allowed_per_switch_ohm_at_18p5mA=switch_limit(.0185),
    )


def main():
    files = [SIM / name for name in (
        "return-fixed-equalizer.json", "1608a-return-drive.json", "transformer-return-window.json",
        "return-ideal-correction.json",
    )]
    equalizer, winding, window, supply = [json.loads(path.read_text()) for path in files]
    allocation = supply["supply_15V_allocation_A"]
    ports = {(row["state"], row["Hz"]): row for row in window["loads"]}
    rows = []
    for case in winding["rows"]:
        for tone in case["tones"]:
            hz = tone["Hz"]
            front_current = equalizer["buffer_and_equalizer_current"][str(hz)]["additional_positive_A"]
            rows.append(compare_tone(case, tone, ports[case["state"], hz], front_current, allocation))
    result = dict(
        checkpoint="CB-388", hardware_verified=False, sources=[TI, HEROIC],
        source_sha256={path.name: sha256(path.read_bytes()).hexdigest() for path in files},
        rail_V=RAIL_V, allocation_A=allocation, pad_ratio_28dB_vs_20dB=10**(-8 / 20),
        scope=SCOPE, rows=rows,
    )
    (SIM / "return-driver-candidates.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    high_frequency = [row for row in rows if row["Hz"] == 20000]
    print("HF allowances:", min(row["idle_plus_omitted_loss_limit_A_at_90mohm"] for row in high_frequency),
          min(row["allowed_per_switch_ohm_at_10mA"] for row in high_frequency))
    print("peak bridge current:", max(row["bridge_Apk"] for row in high_frequency))


if __name__ == "__main__":
    main()
