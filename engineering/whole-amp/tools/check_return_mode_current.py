"""Budget the effects-return driver in the mode required by its pulse qualifier."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

SIM = Path(__file__).resolve().parents[1] / "simulation"
NOTE = "https://www.ti.com/lit/an/sloa238a/sloa238a.pdf"
CASE = ("state", "leakage_low_uH", "copper_scale", "magnetizing_basis")


def mode_tables(pdf):
    pages = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True)
    tables = {}
    for number, mode in [(3, "BD"), (4, "Hybrid")]:
        section = pages.rsplit(f"Table {number}. Saved Power in {mode} Mode", 1)[1]
        values = re.findall(r"^\s*(6|12|18|24)\s+(\d+)\s+(\d+)\s+(\d+)[ \t]*$", section, re.M)[:4]
        by_volts = {int(v): {"right_on_mA": int(on), "right_off_mA": int(off)}
                    for v, on, off, saved in values if int(on) - int(off) == int(saved)}
        assert set(by_volts) == {6, 12, 18, 24}
        estimated = {key: (by_volts[12][key] + by_volts[18][key]) / 2 for key in by_volts[12]}
        tables[mode] = dict(published_by_V=by_volts, estimated_at_15V_mA=estimated)
    # AVCC is listed separately in Table 1. Check the two tied-voltage rows and their watts.
    first = pages.rsplit("Table 1. Saved Power in BD Mode", 1)[1].split("Table 2.")[0]
    for v, pvcc in [(12, 21), (18, 32)]:
        assert re.search(rf"^\s*{v}\s+{pvcc}\s+4\s+{v * (pvcc + 4)}\s*$", first, re.M)
    return tables


def main(pdf):
    tables = mode_tables(pdf)
    files = [SIM / n for n in ("return-driver-candidates.json", "return-fixed-equalizer.json", "return-pulse-qualifier.json")]
    driver, equalizer, timer = [json.loads(p.read_text()) for p in files]
    assert timer["checkpoint"] == "CB-392"
    current = tables["BD"]["estimated_at_15V_mA"]["right_off_mA"] / 1000
    front = equalizer["buffer_and_equalizer_current"]
    fit = {tuple(row[k] for k in CASE) for row in equalizer["rows"] if row["clean_and_drive_fit"]}
    rows = []
    for trial in driver["rows"]:
        key = tuple(trial[k] for k in CASE)
        audio = trial["raw_drive_W"] / driver["rail_V"] + front[str(trial["Hz"])]["additional_positive_A"]
        assert abs(driver["allocation_A"] - audio - trial["idle_plus_omitted_loss_limit_A_at_90mohm"]) < 1e-10
        rows.append(dict(**dict(zip(CASE, key)), Hz=trial["Hz"], clean_and_drive_fit=key in fit,
                         audio_and_front_A=audio, PVCC_only_estimate_A=audio + current,
                         with_analog_reserve_A=audio + current + .004, with_protection_reserve_A=audio + current + .005))
    eligible = [r for r in rows if r["clean_and_drive_fit"]]
    upper_hf = [r for r in rows if r["Hz"] == 20000]
    assert len(rows) == 72 and len(eligible) == 6 and len(upper_hf) == 24
    fitted = max(r["with_protection_reserve_A"] for r in eligible)
    screen = max(r["with_protection_reserve_A"] for r in upper_hf)
    result = dict(checkpoint="CB-394", hardware_verified=False, source=NOTE, source_pdf_sha256=sha256(pdf.read_bytes()).hexdigest(),
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files}, tables=tables, rail_V=driver["rail_V"],
                  previous_allocation_A=driver["allocation_A"], separate_analog_trial_A=.004, protection_trial_A=.001,
                  two_fitting_networks_max_A=fitted, all_20kHz_supply_trial_A=screen, loss_sensitivity_W=.20,
                  loss_sensitivity_A=screen + .20 / driver["rail_V"], rows=rows,
                  scope="SLOA238A tables 3 and 4 label the current PVCC. Table 1 gives separate AVCC figures under other conditions. Interpolate at 15 V with the right channel off. Reserve 4 mA for analog supply and 1 mA for the protection path in the supply sizing trial. Actual combined current, hot parts and incremental magnetics and switching losses require measurement.")
    (SIM / "return-mode-current.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(tables, fitted, screen, result["loss_sensitivity_A"])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
