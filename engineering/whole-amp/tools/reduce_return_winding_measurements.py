"""Reduce small-signal terminal measurements of a loose return transformer."""
import argparse
import cmath
import csv
import hashlib
import io
import json
import math
from pathlib import Path

SIM = Path(__file__).resolve().parents[1] / "simulation"
MODEL = SIM / "return-winding-test-loads.json"
FREQUENCIES = ("20", "82.4", "440", "1000", "5000", "10000", "20000")
LOADS = ("light", "heavy", "check")
TEXT = ("winding_unit_id", "measurement_source", "instrument_and_calibration_reference")
COMPONENTS = ("light_R_ohm", "heavy_R_ohm", "check_R_ohm", "check_C_pF",
              "probe_R_ohm", "probe_C_pF", "common_lead_C_pF")
LIMITS = ("ratio_magnitude_error_percent", "ratio_phase_error_deg")
READINGS = tuple(key + suffix for key in LOADS for suffix in ("_gain_V_per_V", "_phase_deg"))
HEADER = ("field", "setup_value", "absolute_error", *FREQUENCIES)

HELP = """Copy return-winding-measurement-template.csv. Use one identified loose winding,
one polarity convention and one probe/lead setup. Enter the reading source,
unit ID and instrument/calibration record in setup_value. Enter measured two
load resistances, check parallel RC, probe parallel RC and added common lead
capacitance with their absolute bounded errors (ohms or pF as named). Exclude
lead capacitance already included in the probe value. Fit loads are resistive;
include any appreciable load-specific parasitics in a separate fixture review.
For the two ratio-error rows enter worst-case magnitude error (% of indicated
ratio) and phase error (degrees) in setup_value, covering every used ratio and
both channels. Include calibration, repeatability, rounding and channel skew.
Use bounds, not one-sigma errors. Enter measured gain and signed phase in the
frequency columns (positive phase means the high winding leads).
H = V(blue relative to brown) / V(white relative to black);
measure both terminal voltages for each load. Do not substitute generator
settings. Measure the independent parallel RC without using it to adjust the fit.

Default: all seven frequencies. --frequency 1000: preliminary single-frequency
review only; the other frequency columns can remain blank. Output goes to
stdout. Exit 0 means the requested data are consistent within declared bounds;
1 means mismatch or insufficient resolution; 2 means invalid input. No status
signs off the part, audio response or hardware. --json includes complex pairs
as [real, imaginary], model and CSV digests, and bounded uncertainty details.
"""


def number(value, name):
    try:
        out = float(value)
    except ValueError:
        raise ValueError(f"{name}: enter a number") from None
    if not math.isfinite(out):
        raise ValueError(f"{name}: expected a finite number")
    return out


def read_csv(raw_csv, frequencies):
    rows = {}
    with io.StringIO(raw_csv.decode("utf-8-sig"), newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if tuple(next(reader, ())) != HEADER:
            raise ValueError("CSV header does not match the measurement template")
        for cells in reader:
            if not cells or all(not cell.strip() for cell in cells):
                continue
            if len(cells) != len(HEADER):
                raise ValueError(f"CSV line {reader.line_num}: expected {len(HEADER)} cells")
            key, *values = (cell.strip() for cell in cells)
            if key in rows:
                raise ValueError(f"Duplicate row: {key}")
            if key not in (*TEXT, *COMPONENTS, *LIMITS, *READINGS):
                raise ValueError(f"Unknown field: {key}")
            setup, error, *by_frequency = values
            if key in READINGS:
                if setup or error:
                    raise ValueError(f"{key}: use frequency columns for readings")
            elif any(by_frequency) or (key not in COMPONENTS and error):
                raise ValueError(f"{key}: use the setup columns for this field")
            rows[key] = values
    missing = set((*TEXT, *COMPONENTS, *LIMITS, *READINGS)) - rows.keys()
    if missing:
        raise ValueError(f"Missing rows: {', '.join(sorted(missing))}")
    metadata = {k: rows[k][0] for k in TEXT}
    if not all(metadata.values()):
        raise ValueError("Enter winding unit ID, measurement source and instrument/calibration reference")
    parts = {}
    for key in COMPONENTS:
        v, error = (number(c, key) for c in rows[key][:2])
        if error <= 0 or v < 0 or (key.endswith("_R_ohm") and v <= error):
            raise ValueError(f"{key}: require nonnegative reading, positive bound and R greater than its bound")
        parts[key] = (v, error)
    if parts["check_C_pF"][0] <= 0 or parts["probe_C_pF"][0] <= 0:
        raise ValueError("Enter the positive check and probe capacitances")
    percent, deg = (number(rows[k][0], k) for k in LIMITS)
    if not (0 < percent < 100 and 0 < deg <= 180):
        raise ValueError("Enter ratio-error bounds: 0 < magnitude (%) < 100 and 0 < phase (°) ≤ 180")
    readings = {}
    for i, hz in enumerate(FREQUENCIES, 2):
        readings[hz] = {}
        for load in LOADS:
            gain, angle = (rows[load + s][i] for s in ("_gain_V_per_V", "_phase_deg"))
            if not (gain or angle) and hz not in frequencies:
                continue
            mag = number(gain, f"{hz} Hz {load} magnitude")
            ang = number(angle, f"{hz} Hz {load} phase")
            if mag <= 0:
                raise ValueError(f"{hz} Hz {load}: gain magnitude must be positive")
            readings[hz][load] = cmath.rect(mag, math.radians(ang))
    return metadata, parts, percent, deg, readings


def gain_range(inverse, error):
    """A complex disk for 1/H gives these magnitude and phase bounds for H."""
    if abs(inverse) <= error:
        return None
    gain = 1 / inverse
    return dict(complex_V_per_V=[gain.real, gain.imag], magnitude_V_per_V=abs(gain),
                phase_deg=math.degrees(cmath.phase(gain)),
                magnitude_interval_V_per_V=[1 / (abs(inverse) + error), 1 / (abs(inverse) - error)],
                phase_error_deg=math.degrees(math.asin(error / abs(inverse))),
                complex_gain_relative_error_bound=error / (abs(inverse) - error))


def frequency_result(hz, h, parts, inverse_error, model_rows):
    omega_pF = math.tau * float(hz) * 1e-12
    conductance, errors = {}, {}
    for name in (*LOADS, "probe"):
        r, dr = parts[name + "_R_ohm"]
        conductance[name] = 1 / r
        errors[name] = (dr / (r - dr)) / r
    c, dc = parts["check_C_pF"]
    ycheck = conductance["check"] + 1j * omega_pF * c
    ucheck = errors["check"] + omega_pF * dc
    cp, dcp = parts["probe_C_pF"]
    cl, dcl = parts["common_lead_C_pF"]
    probe = conductance["probe"] + 1j * omega_pF * (cp + cl)
    uprobe = errors["probe"] + omega_pF * (dcp + dcl)
    f1, f2, f3 = (1 / h[k] for k in LOADS)
    uf1, uf2, uf3 = (abs(f) * inverse_error for f in (f1, f2, f3))
    g1, g2 = conductance["light"], conductance["heavy"]
    dg1, dg2 = errors["light"], errors["heavy"]
    delta, udelta = g2 - g1, dg1 + dg2
    result = dict(Hz=float(hz), issues=[])
    if abs(delta) <= udelta:
        result["issues"].append("The two measured load conductances overlap within uncertainty.")
        return result
    if abs(f2 - f1) <= uf1 + uf2:
        result["issues"].append("The two measured inverse gains are indistinguishable within uncertainty.")
    if any(abs(ycheck - g) <= ucheck + dg for g, dg in ((g1, dg1), (g2, dg2))):
        result["issues"].append("The independent RC admittance overlaps a fitted load within uncertainty.")

    slope = (f2 - f1) / delta
    intercept = f1 - slope * (g1 + probe)
    result.update(A_dimensionless=[intercept.real, intercept.imag], B_ohm=[slope.real, slope.imag])

    def estimate(y_minus_probe, uncertainty):
        # P cancels exactly for the check measured with the same probe. For
        # the unprobed receiver it must be subtracted with its own uncertainty.
        t = (y_minus_probe - g1) / delta
        ut = (uncertainty + dg1 + abs(t) * udelta) / (abs(delta) - udelta)
        inverse = f1 + t * (f2 - f1)
        bound = abs(1 - t) * uf1 + abs(t) * uf2 + ut * (abs(f2 - f1) + uf1 + uf2)
        return inverse, bound

    predicted, upred = estimate(ycheck, ucheck)
    residual, budget = abs(predicted - f3), upred + uf3
    check = gain_range(predicted, upred)
    result["independent_check"] = dict(
        measured_gain_V_per_V=abs(h["check"]), measured_phase_deg=math.degrees(cmath.phase(h["check"])),
        predicted=check, inverse_gain_residual=residual, inverse_gain_budget=budget,
        residual_over_budget=residual / budget)
    if residual > budget:
        result["issues"].append("Independent RC residual exceeds the combined inverse-gain bounds.")
    if check is None or all(abs(predicted - f) <= upred + uf for f, uf in ((f1, uf1), (f2, uf2))):
        result["issues"].append("Independent RC prediction lacks resolution against the calibration readings.")
    receivers = {}
    for state in ("active", "muted"):
        row = model_rows[(state, float(hz))]
        y = complex(*row["port_Y_S"])
        inverse, bound = estimate(y - probe, uprobe)
        port = gain_range(inverse, bound)
        receiver = complex(*row["JR1_per_port"])
        jr1 = gain_range(inverse / receiver, bound / abs(receiver))
        receivers[state] = dict(modeled_port_Y_S=row["port_Y_S"], loaded_winding=port,
                                JR1_including_modeled_receiver=jr1)
        if port is None:
            result["issues"].append(f"{state}: measurement bounds do not give a finite gain interval.")
    result["receiver_loads"] = receivers
    return result


def run(path, requested_hz):
    frequencies = [requested_hz] if requested_hz else FREQUENCIES
    raw_csv = path.read_bytes()
    metadata, parts, percent, deg, readings = read_csv(raw_csv, frequencies)
    raw_model = MODEL.read_bytes()
    rows = {(r["state"], r["Hz"]): r for r in json.loads(raw_model)["rows"]}
    # Bound true 1/H relative to indicated 1/H at both radial uncertainty extremes.
    angle = math.radians(deg)
    inverse_error = max(abs(cmath.rect(1 / (1 + e), angle) - 1) for e in (-percent / 100, percent / 100))
    results = [frequency_result(f, readings[f], parts, inverse_error, rows) for f in frequencies]
    return dict(
        coverage="partial, one frequency" if requested_hz else "complete seven-frequency collection",
        status="unresolved or inconsistent" if any(r["issues"] for r in results) else "consistent within stated bounds",
        hardware_signed_off=False, source=metadata, source_csv_sha256=hashlib.sha256(raw_csv).hexdigest(),
        measured_fixture={key: {"value": value, "absolute_error": error} for key, (value, error) in parts.items()},
        ratio_magnitude_error_percent=percent, ratio_phase_error_deg=deg,
        modeled_receiver_source=MODEL.name, receiver_model_sha256=hashlib.sha256(raw_model).hexdigest(),
        scope="Small-signal loose winding. Receiver admittance and JR1/port are modeled, with their uncertainty excluded. Measurement bounds assume linear behavior, the same calibrated probe/leads on all loads, and frequency accuracy sufficient for the stated load bounds. No large-signal, audio-band or hardware sign-off.",
        rows=results)


def human(report):
    print(f"{report['coverage']}; {report['status']}. Unit: {report['source']['winding_unit_id']}")
    print("All gains are V/V. Phase is relative to the low-winding terminal voltage.")
    for row in report["rows"]:
        print(f"\n{row['Hz']:g} Hz")
        if "independent_check" in row:
            c = row["independent_check"]
            print(f"  Independent RC inverse-gain residual {c['inverse_gain_residual']:.5g}, "
                  f"combined bound {c['inverse_gain_budget']:.5g} ({c['residual_over_budget']:.3g} × bound)")
        for issue in row["issues"]:
            print("  Review: " + issue)
        for state, loads in row.get("receiver_loads", {}).items():
            for key, label in (("loaded_winding", "high/low winding"), ("JR1_including_modeled_receiver", "JR1/low")):
                point = loads[key]
                if point:
                    lo, hi = point["magnitude_interval_V_per_V"]
                    print(f"  {state} {label}: {point['magnitude_V_per_V']:.5g} V/V [{lo:.5g}, {hi:.5g}], "
                          f"{point['phase_deg']:.4g}° ± {point['phase_error_deg']:.3g}°")
    print(report["scope"])


def main():
    p = argparse.ArgumentParser(description=__doc__, epilog=HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv", type=Path, help="filled copy of return-winding-measurement-template.csv")
    p.add_argument("--frequency", choices=FREQUENCIES, metavar="Hz", help="one listed frequency for a preliminary check")
    p.add_argument("--json", action="store_true", help="print the full machine-readable report")
    options = p.parse_args()
    try:
        report = run(options.csv, options.frequency)
        serialized = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, ArithmeticError, csv.Error) as exc:
        p.exit(2, f"Measurement input error: {exc}\n")
    if options.json:
        print(serialized)
    else:
        human(report)
    return int(any(r["issues"] for r in report["rows"]))


if __name__ == "__main__":
    raise SystemExit(main())
