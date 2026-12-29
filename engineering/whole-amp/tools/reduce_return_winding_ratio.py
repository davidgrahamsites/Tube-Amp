"""Measure the fundamental voltage ratio of a loose winding with two simultaneous channels."""
import argparse
import cmath
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

from reduce_return_winding_capture import read_capture
from reduce_return_winding_measurements import LOADS


HEADER = ("time_s", "low_winding_V", "high_winding_V")


def gain_fields(ratio):
    return {"gain_V_per_V": abs(ratio), "phase_deg": math.degrees(cmath.phase(ratio))}


def fit_pair(trace, start, stop, hz):
    """Fit each recorded voltage to DC + a cosine + a sine at the measured frequency."""
    t, low, high = trace[(trace[:, 0] >= start) & (trace[:, 0] <= stop)].T
    if len(t) < 4:
        raise ValueError("Too few samples to check the sine fit. Record at a higher sample rate.")
    gaps = np.diff(np.r_[start, t, stop])
    if max(gaps) * hz >= 0.5:
        raise ValueError("A sampling gap reaches half a cycle. Record at a higher sample rate.")
    angle = math.tau * hz * (t - start)
    basis = np.column_stack((np.ones(len(t)), np.cos(angle), np.sin(angle)))
    channels = np.column_stack((low, high))
    # Each sample represents the interval bounded by its midpoints to its neighbors.
    edges = np.r_[start, t[:-1] + np.diff(t) / 2, stop]
    weights = np.sqrt(np.diff(edges) / (stop - start))
    coeff, _, rank, _ = np.linalg.lstsq(basis * weights[:, None], channels * weights[:, None], rcond=None)
    if rank != 3:
        raise ValueError("The sample phases do not resolve a sine wave.")
    phasors = coeff[1] - 1j * coeff[2]
    floor = 64 * np.finfo(float).eps * np.max(abs(channels), axis=0)
    if np.any(abs(phasors) <= floor):
        raise ValueError("One channel has no resolvable fundamental voltage.")
    residual = channels - basis @ coeff
    stats = {}
    for i, name in enumerate(("low", "high")):
        stats[name] = {"indicated_fundamental_Vrms": float(abs(phasors[i]) / math.sqrt(2)),
                       "offset_V": float(coeff[0, i]),
                       "fit_residual_Vrms": float(np.linalg.norm(weights * residual[:, i]))}
    return complex(phasors[1] / phasors[0]), stats


def read_pair(path, hz, cycles, header=HEADER):
    raw = path.read_bytes()
    trace = read_capture(raw, headers=(header,))
    stop = trace[-1, 0]
    period = 1 / hz
    start = stop - cycles * period
    tol = 8 * math.ulp(max(abs(start), abs(stop), period))
    if start < trace[0, 0] - tol:
        raise ValueError(f"{path.name}: need {cycles} complete settled cycles.")
    start = max(start, trace[0, 0])
    ratio, stats = fit_pair(trace, start, stop, hz)
    first, _ = fit_pair(trace, start, start + period, hz)
    last, _ = fit_pair(trace, stop - period, stop, hz)
    record = {"file": path.name, "sha256": sha256(raw).hexdigest(),
              "indicated_ratio": gain_fields(ratio), "channels": stats,
              "last_over_first_cycle_ratio": gain_fields(last / first)}
    return ratio, record


def winding_setup(unit, low_terminals, high_terminals):
    if unit is None and low_terminals is None and high_terminals is None:
        return None
    if not unit or not unit.strip() or low_terminals is None or high_terminals is None:
        raise ValueError("Supply --unit, --low-terminals and --high-terminals together.")
    setup = {"unit": unit.strip()}
    for channel, terminals in (("low", low_terminals), ("high", high_terminals)):
        if len(terminals) != 2:
            raise ValueError(f"Give the {channel} winding's positive and reference terminals in order.")
        positive, reference = (name.strip() for name in terminals)
        if not positive or not reference or positive == reference:
            raise ValueError(f"The {channel} winding needs two distinct, named terminals.")
        setup[channel] = {"positive": positive, "reference": reference}
    return setup


def run(measurement, calibration, hz, cycles, load, *, unit=None, low_terminals=None, high_terminals=None):
    if not math.isfinite(hz) or hz <= 0 or cycles < 2:
        raise ValueError("Use a positive measured frequency and at least two complete settled cycles.")
    setup = winding_setup(unit, low_terminals, high_terminals)
    measured, test_record = read_pair(measurement, hz, cycles)
    correction, cal_record = read_pair(calibration, hz, cycles)
    corrected = gain_fields(measured / correction)
    report = {"frequency_Hz": hz, "cycles": cycles, "measurement": test_record,
              "same_source_calibration": cal_record, "corrected_ratio": corrected,
              "worksheet_fields": {f"{load}_{name}": value for name, value in corrected.items()},
              "scope": "Positive phase means the high-winding voltage leads the low-winding voltage. "
                       "Each channel measures its positive terminal relative to its reference terminal. "
                       "Correction removes the measured channel-to-channel complex voltage ratio. "
                       "Inspect waveforms, residuals, first/last agreement and calibration repeatability. "
                       "Enter instrument and fixture uncertainty separately in the worksheet."}
    if setup is not None:
        report["winding_setup"] = setup
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurement", type=Path, help="Time plus simultaneous low- and high-winding voltages (V)")
    parser.add_argument("--calibration", required=True, type=Path, help="Same two probe chains on one same-polarity sine")
    parser.add_argument("--frequency-hz", type=float, required=True, help="Measured frequency, same for both captures")
    parser.add_argument("--load", required=True, choices=LOADS, help="Row pair in the winding worksheet")
    parser.add_argument("--cycles", type=int, default=4, help="Complete cycles at the end of each capture")
    setup = parser.add_argument_group("Optional sample identification (supply all three)")
    setup.add_argument("--unit", help="Transformer model and sample identifier")
    setup.add_argument("--low-terminals", nargs=2, metavar=("POSITIVE", "REFERENCE"),
                       help="Terminal labels for low_winding_V")
    setup.add_argument("--high-terminals", nargs=2, metavar=("POSITIVE", "REFERENCE"),
                       help="Terminal labels for high_winding_V")
    args = parser.parse_args()
    try:
        report = run(args.measurement, args.calibration, args.frequency_hz, args.cycles, args.load,
                     unit=args.unit, low_terminals=args.low_terminals, high_terminals=args.high_terminals)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, ArithmeticError, csv.Error, np.linalg.LinAlgError) as error:
        parser.exit(2, f"Ratio capture error: {error}\n")


if __name__ == "__main__":
    main()
