"""Check measured small-signal power at both ports of one loose return transformer."""
import argparse
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path

from reduce_return_winding_measurements import FREQUENCIES, LOADS
from reduce_return_winding_capture import read_capture
from reduce_return_winding_ratio import read_pair, fit_pair
from reduce_return_winding_shunt import HEADER as SHUNT_HEADER, run as read_shunt

HIGH = ("time_s", "white_V", "blue_minus_brown_V")
CONFIG = ("shunt_ohm", "black_probe_ohm", "black_probe_pF", "white_actual_per_indicated",
          "actual_hz", "frequency_bound_hz", "high_total_conductance_uS", "conductance_bound_uS",
          "winding_voltage_bound_V", "winding_current_bound_A", "current_phase_bound_deg",
          "high_voltage_bound_V", "max_residual_percent", "match_bound_percent")
PATHS = ("input_before", "input_after", "shunt_calibration", "output", "output_calibration")
FIELDS = ("unit", "source_kind", "fixture_record", "load", "target_hz", *CONFIG, *PATHS)
HELP = """Keep the loose 1608A isolated from the amplifier. Use the same fixed source, shunt,
high load, frequency, gain ranges and probe terminations for the entire sequence. CH1
always reads white relative to the source return. For before/after, CH2 reads black
relative to the same return (CB-462). In between, read white and a buffered isolated
blue-minus-brown probe using the output columns time_s,white_V,blue_minus_brown_V.
Both probes must keep their original terminal load when their buffered outputs are
switched. Never connect an ordinary scope ground to a high winding lead. The two
calibration files use the same headers as their respective recordings and have both
tips on the same signal with identical polarity. Keep original CSVs. Four settled
cycles are analyzed. For all three readings, verify that the load and windings remain
linear at the applied level and that the scope and probe ranges do not clip.

Fill a copy of return-winding-power-template.csv. Paths are relative to that copy.
fixture_record must identify this transformer, instruments, settings, temperature,
grounding and unchanged burdens, and document absolute calibration, residual limits,
source repeatability, half-excitation test, fixture losses and uncertainty. match_bound
covers drive and transfer variation between captures. high_total_conductance_uS is the
real part of measured effective high port admittance, including the actual resistor,
probe, capacitor dissipation and leads. Supply a positive bounded error for the
total conductance and absolute error floors for corrected terminal volts, winding
amps and their relative phase at each range/frequency. Include shunt tolerance,
finite probe input and white-minus-black subtraction in these final-port bounds.
Include both high-channel and absolute white-scale errors in high_voltage_bound_V.
All bounds must cover calibration, noise, repeatability and frequency uncertainty.
Exchange of buffered outputs, fixture repeatability and any distortion require a
documented bound from the bench. The calculator tests fundamental real power only.
It cannot establish saturated, hot or full-driver power from small-signal readings.

Status 0 means the measured loss interval is strictly positive in every submitted
row. Status 1 means review or insufficient resolution. Status 2 means invalid input.
With --point LOAD HZ, review one row only. Omit it for all 21 rows. No status releases
the transformer. The original gain/phase worksheet remains a separate receiver check."""


def cosine_interval(degrees, error):
    lo, hi = math.radians(degrees - error), math.radians(degrees + error)
    values = [math.cos(lo), math.cos(hi)]
    for k in range(math.ceil(lo / math.pi), math.floor(hi / math.pi) + 1):
        values.append((-1) ** k)
    return min(values), max(values)


def power_bounds(v, i, phi, dv, di, dphi):
    values = [a * b * c for a in (max(0, v - dv), v + dv)
              for b in (max(0, i - di), i + di)
              for c in cosine_interval(phi, dphi)]
    return min(values), max(values)


def cycle_drift(path, header, hz, cycles=4):
    """Check individual amplitudes as well as the existing relative-gain stability metric."""
    trace = read_capture(path.read_bytes(), headers=(header,))
    end = trace[-1, 0]
    samples = []
    for i in range(cycles):
        start = max(trace[0, 0], end-(cycles-i)/hz)
        _, channels = fit_pair(trace, start, end-(cycles-i-1)/hz, hz)
        samples.append([channels[ch]["indicated_fundamental_Vrms"] for ch in ("low", "high")])
    return [100*(max(column)/min(column)-1) for column in zip(*samples)]


def quality(record, residual, phase, magnitude):
    for ch in record["channels"].values():
        if ch["fit_residual_Vrms"] > ch["indicated_fundamental_Vrms"] * residual / 100:
            return False
    drift = record["last_over_first_cycle_ratio"]
    return abs(drift["gain_V_per_V"] - 1) <= magnitude / 100 and abs(drift["phase_deg"]) <= phase


def calculate(row, base):
    p = {key: float(row[key]) for key in CONFIG}
    if any(not math.isfinite(v) or v <= 0 for k, v in p.items() if k != "black_probe_pF"):
        raise ValueError("Positive finite measured quantities and bounds are required.")
    if not math.isfinite(p["black_probe_pF"]) or p["black_probe_pF"] < 0:
        raise ValueError("Invalid black probe capacitance.")
    if p["current_phase_bound_deg"] > 180 or max(p["max_residual_percent"], p["match_bound_percent"]) >= 100:
        raise ValueError("Invalid phase, fit or repetition bound.")
    f = p["actual_hz"]
    target = float(row["target_hz"])
    df = p["frequency_bound_hz"]
    if abs(f - target) > df or df >= min(abs(target-float(t)) for t in FREQUENCIES if float(t) != target) / 2 or df >= f:
        raise ValueError("Frequency and its bound do not identify the stated target.")
    g, dg = [p[k] * 1e-6 for k in ("high_total_conductance_uS", "conductance_bound_uS")]
    if dg >= g:
        raise ValueError("Conductance uncertainty reaches zero.")
    files = {key: base / row[key] for key in PATHS}
    if len({path.resolve() for path in files.values()}) != len(PATHS):
        raise ValueError("Use separate raw records for each acquisition and calibration.")
    scale = p["white_actual_per_indicated"]
    def shunt(key):
        return read_shunt(files[key], files["shunt_calibration"], f, 4, p["shunt_ohm"],
                          p["black_probe_ohm"], p["black_probe_pF"], scale)
    before, after = shunt("input_before"), shunt("input_after")
    output, out_record = read_pair(files["output"], f, 4, HIGH)
    cal, out_cal = read_pair(files["output_calibration"], f, 4, HIGH)
    records = [before["measurement"], after["measurement"], before["same_source_calibration"], out_record, out_cal]
    if len({r["sha256"] for r in records[:2]}) != 2:
        raise ValueError("Before/after records have identical bytes; supply an independent repeat.")
    x, y = before["fundamental"], after["fundamental"]
    dv, di, dp = (p[k] for k in ("winding_voltage_bound_V", "winding_current_bound_A", "current_phase_bound_deg"))
    repeat = p["match_bound_percent"]
    toler = repeat / 100
    issues = []
    names = ("input_before", "input_after", "shunt_calibration", "output", "output_calibration")
    for name, record in zip(names, records):
        header = HIGH if name in ("output", "output_calibration") else SHUNT_HEADER
        record["per_channel_cycle_amplitude_spread_percent"] = cycle_drift(files[name], header, f)
    if any(max(r["per_channel_cycle_amplitude_spread_percent"]) > repeat for r in records):
        issues.append("At least one channel changed amplitude during the four settled cycles.")
    if not all(quality(r, p["max_residual_percent"], dp, repeat) for r in records):
        issues.append("A waveform or calibration exceeds the declared residual or first/last stability limit.")
    white = scale * out_record["channels"]["low"]["indicated_fundamental_Vrms"]
    for term in (x, y):
        if abs(white - term["white_to_common_Vrms"]) > toler * white:
            issues.append("Common white reference moved between input and output captures.")
            break
    if (abs(x["winding_Arms"] - y["winding_Arms"]) > 2 * di + toler * x["winding_Arms"]
        or abs(x["white_to_black_Vrms"] - y["white_to_black_Vrms"]) > 2 * dv + toler * x["white_to_black_Vrms"]
        or abs(math.remainder(x["current_leads_winding_voltage_deg"] - y["current_leads_winding_voltage_deg"], 360)) > 2 * dp):
        issues.append("Input winding readings moved between repeats.")
    inputs = []
    for term in (x, y):
        v, i = term["white_to_black_Vrms"], term["winding_Arms"]
        if v <= dv or i <= di:
            issues.append("The terminal voltage or current interval reaches zero.")
        inputs.append(power_bounds(v, i, term["current_leads_winding_voltage_deg"], dv, di, dp))
    pin = [min(t[0] for t in inputs), max(t[1] for t in inputs)]
    # Translate output amplitude to each actual input pass using measured white volts.
    # Positive transfer variations and the absolute voltage error are enlarged together.
    high = [abs(output / cal) * term["white_to_common_Vrms"] for term in (x, y)]
    dh = p["high_voltage_bound_V"]
    high_bound = [max(0, min(high) - dh) * (1 - toler), (max(high) + dh) * (1 + toler)]
    if high_bound[0] <= 0:
        issues.append("The high winding voltage interval reaches zero.")
    pout = [high_bound[0]**2 * (g - dg), high_bound[1]**2 * (g + dg)]
    loss = [pin[0] - pout[1], pin[1] - pout[0]]
    if issues:
        status = "unusable recording"
    elif loss[1] < 0:
        status = "contradictory negative loss"
    elif loss[0] <= 0:
        status = "loss unresolved"
    else:
        status = "positive loss resolved"
    currents = [term["winding_Arms"] for term in (x, y)]
    return dict(winding_current_Arms_interval=[max(0, min(currents)-di), max(currents)+di], load=row["load"], target_Hz=float(row["target_hz"]), actual_Hz=f,
                status=status, issues=issues, measured_before=x, measured_after=y,
                corrected_high_over_white_V_per_V=abs(output / cal), high_Vrms_interval=high_bound,
                external_conductance_S_interval=[g-dg, g+dg], input_real_W_interval=pin,
                loaded_output_real_W_interval=pout, transformer_loss_W_interval=loss,
                settings_and_bounds=p, captures={name: {"path":row[name], "record":r}
                    for name, r in zip(names, records)})


def run(path, point=None):
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(reader.fieldnames or []) != FIELDS:
        raise ValueError("Use the header from the power template.")
    found, chosen = set(), []
    for row in reader:
        key = (row["load"], row["target_hz"])
        if None in row or None in row.values() or key in found or key[0] not in LOADS or key[1] not in FREQUENCIES:
            raise ValueError("Invalid, duplicated or malformed load/frequency row.")
        found.add(key)
        if point is None or key == tuple(point):
            chosen.append(row)
    wanted = {(load, f) for load in LOADS for f in FREQUENCIES} if point is None else {tuple(point)}
    if { (r["load"],r["target_hz"]) for r in chosen } != wanted:
        raise ValueError("Missing requested load/frequency row.")
    identity = {(r["unit"].strip(), r["source_kind"], r["fixture_record"]) for r in chosen}
    if len(identity) != 1:
        raise ValueError("All requested rows must identify one unit, source kind and fixture record.")
    unit, kind, fixture = identity.pop()
    if not unit or kind not in ("bench","synthetic") or not fixture:
        raise ValueError("Identify the unit, source kind (bench or synthetic) and fixture/calibration record.")
    evidence = (path.parent / fixture).read_bytes()
    if not evidence.strip():
        raise ValueError("The fixture/calibration record is empty.")
    results = [calculate(row, path.parent) for row in chosen]
    readings = [r["captures"][k]["record"]["sha256"] for r in results
                for k in ("input_before", "input_after", "output")]
    if len(readings) != len(set(readings)):
        raise ValueError("A measured trace was reused for different acquisitions.")
    return dict(checkpoint="CB-469", hardware_verified=False, unit=unit, source_kind=kind,
                manifest_sha256=sha256(raw).hexdigest(), fixture_record=fixture,
                fixture_sha256=sha256(evidence).hexdigest(), rows=results,
                resolved_count=sum(r["status"]=="positive loss resolved" for r in results),
                scope="Settled fundamental real watts and measured port-current on the loose winding at this drive and load. Full-level driver supply, efficiency, waveforms, timing and temperature require independent checks.")


def main():
    p = argparse.ArgumentParser(description=__doc__, epilog=HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("manifest", type=Path)
    p.add_argument("--point", nargs=2, metavar=("LOAD","HZ"))
    args=p.parse_args()
    try:
        result=run(args.manifest,args.point)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, ArithmeticError, csv.Error) as exc:
        p.exit(2, f"Power measurement input error: {exc}\n")
    return int(result["resolved_count"] != len(result["rows"]))


if __name__ == "__main__":
    raise SystemExit(main())
