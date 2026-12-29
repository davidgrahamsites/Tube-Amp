"""Reduce a steady, simultaneous loose-transformer scope capture to terminal current and power."""
import argparse
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path

import numpy as np


INPUT_COLUMNS = ("time_s", "low_winding_V", "shunt_V")
OUTPUT_COLUMN = "high_winding_V"


def read_capture(raw, headers=(INPUT_COLUMNS, (*INPUT_COLUMNS, OUTPUT_COLUMN))):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    header = tuple(next(reader, ()))
    if header not in headers:
        choices = " or ".join(",".join(columns) for columns in headers)
        raise ValueError(f"Use columns {choices}.")
    rows = []
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"Line {reader.line_num} has the wrong number of columns.")
        rows.append([float(value) for value in row])
    if len(rows) < 3:
        raise ValueError("The capture needs a time series.")
    trace = np.asarray(rows)
    if not np.all(np.isfinite(trace)) or np.any(np.diff(trace[:, 0]) <= 0):
        raise ValueError("All readings must be finite, in strictly increasing time order.")
    return trace


def window(trace, start, stop):
    t = trace[:, 0]
    inside = trace[(t > start) & (t < stop)]
    edges = [[edge, *(np.interp(edge, t, column) for column in trace[:, 1:].T)]
             for edge in (start, stop)]
    return np.vstack((edges[0], inside, edges[1]))


def reduce_window(trace, shunt_ohm, high_load_ohm, capacitance_pF):
    t, low_V, shunt_V = trace[:, :3].T
    current_A = shunt_V / shunt_ohm
    duration = t[-1] - t[0]

    def mean_product(a, b):
        return float(np.trapezoid(a * b, t) / duration)

    voltage_rms = math.sqrt(mean_product(low_V, low_V))
    current_rms = math.sqrt(mean_product(current_A, current_A))
    input_watts = mean_product(low_V, current_A)
    metrics = dict(low_winding_Vrms=voltage_rms, input_Arms=current_rms,
                   sampled_input_peak_A=float(np.max(np.abs(current_A))),
                   input_real_W=input_watts, input_apparent_VA=voltage_rms * current_rms)
    if high_load_ohm is not None:
        high_V = trace[:, 3]
        dissipation = mean_product(high_V, high_V) / high_load_ohm
        capacitor_W = capacitance_pF * 1e-12 * (high_V[-1]**2 - high_V[0]**2) / (2 * duration)
        metrics.update(high_winding_Vrms=math.sqrt(mean_product(high_V, high_V)),
                       high_load_real_W=dissipation, external_capacitor_net_W=float(capacitor_W),
                       input_less_external_load_W=input_watts - dissipation - capacitor_W)
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--frequency-hz", required=True, type=float, help="Measured excitation frequency")
    parser.add_argument("--shunt-ohm", required=True, type=float, help="Measured series current-sense resistance")
    parser.add_argument("--cycles", type=int, default=4, help="Number of complete settled cycles to average")
    parser.add_argument("--high-load-ohm", type=float, help="Total parallel high-side resistance including the probe")
    parser.add_argument("--high-cap-pf", type=float, default=0, help="Total external high-side parallel capacitance")
    args = parser.parse_args()
    try:
        for name, value in (("Frequency", args.frequency_hz), ("Shunt", args.shunt_ohm),
                            ("High-side resistance", args.high_load_ohm)):
            if value is not None and (not math.isfinite(value) or value <= 0):
                raise ValueError(f"{name} must be positive and finite.")
        if not math.isfinite(args.high_cap_pf) or args.high_cap_pf < 0 or args.cycles < 2:
            raise ValueError("Use a finite nonnegative capacitance and at least two settled cycles.")
        raw = args.csv.read_bytes()
        trace = read_capture(raw)
        if (trace.shape[1] == 4) != (args.high_load_ohm is not None):
            raise ValueError("The high winding channel and --high-load-ohm must be supplied together.")
        if args.high_load_ohm is None and args.high_cap_pf:
            raise ValueError("--high-cap-pf needs the high winding channel.")
        period = 1 / args.frequency_hz
        end = trace[-1, 0]
        start = end - args.cycles * period
        tol = 8 * math.ulp(max(abs(start), abs(end), period))
        if start < trace[0, 0] - tol:
            raise ValueError("Record enough settled cycles at the measured frequency.")
        crop = window(trace, max(start, trace[0, 0]), end)
        longest_gap = float(np.max(np.diff(crop[:, 0])))
        if longest_gap * args.frequency_hz >= 0.5:
            raise ValueError("Sampling gaps prevent resolving the fundamental. Recapture faster.")
        setup = (args.shunt_ohm, args.high_load_ohm, args.high_cap_pf)
        first = reduce_window(window(crop, crop[0, 0], crop[0, 0] + period), *setup)
        last = reduce_window(window(crop, end - period, end), *setup)
        result = dict(capture=args.csv.name, capture_sha256=sha256(raw).hexdigest(),
                      frequency_Hz=args.frequency_hz, cycles=args.cycles,
                      shunt_ohm=args.shunt_ohm, total_high_load_ohm=args.high_load_ohm,
                      total_high_cap_pF=args.high_cap_pf, largest_sample_gap_s=longest_gap,
                      mean_over_window=reduce_window(crop, *setup),
                      first_cycle=first, last_cycle=last)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"Capture error: {error}\n")


if __name__ == "__main__":
    main()
