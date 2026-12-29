"""Read a sine test on a loose transformer with two grounded scope inputs and a return shunt."""
import argparse
import cmath
import csv
import json
import math
from pathlib import Path

import numpy as np

from reduce_return_winding_ratio import read_pair


HEADER = ("time_s", "white_V", "black_V")


def run(measurement, calibration, hz, cycles, shunt_ohm, probe_ohm, probe_pF,
        white_scale, low_dcr_ohm=None):
    for name, value in (("frequency", hz), ("shunt", shunt_ohm), ("black probe resistance", probe_ohm),
                        ("white scale", white_scale), ("low winding DC resistance", low_dcr_ohm)):
        if value is not None and (not math.isfinite(value) or value <= 0):
            raise ValueError(f"Use a positive, finite {name}.")
    if cycles < 2 or not math.isfinite(probe_pF) or probe_pF < 0:
        raise ValueError("Use at least two cycles and a finite, nonnegative black-probe capacitance.")
    indicated, test = read_pair(measurement, hz, cycles, HEADER)
    relative_scale, reference = read_pair(calibration, hz, cycles, HEADER)
    # Set phase zero at white. The calibration compares both tips on the same sine wave.
    white = test["channels"]["low"]["indicated_fundamental_Vrms"] * white_scale
    black = white * indicated / relative_scale
    winding = white - black
    if abs(winding) <= 64 * math.ulp(white):
        raise ValueError("White-to-black excitation is unresolved.")
    current = black * (1 / shunt_ohm + 1 / probe_ohm + 2j * math.pi * hz * probe_pF * 1e-12)
    power = winding * current.conjugate()
    metrics = dict(white_to_common_Vrms=white, black_to_common_Vrms=abs(black),
                   white_to_black_Vrms=abs(winding), winding_Arms=abs(current),
                   current_leads_winding_voltage_deg=math.degrees(cmath.phase(current / winding)),
                   winding_input_W=power.real, winding_input_var=power.imag)
    if low_dcr_ohm is not None:
        metrics["low_winding_DCR_times_I1_squared_W"] = low_dcr_ohm * abs(current)**2
    for record in (test, reference):
        channels = record["channels"]
        record["channels"] = {"white": channels["low"], "black": channels["high"]}
    return dict(measurement=test, same_source_calibration=reference, frequency_Hz=hz, cycles=cycles,
                shunt_ohm=shunt_ohm, black_probe_R_ohm=probe_ohm, black_probe_C_pF=probe_pF,
                white_actual_per_indicated=white_scale, measured_low_DCR_ohm=low_dcr_ohm,
                fundamental=metrics, scope="Settled fundamental only. Inspect residuals and noise floor. "
                "White is the absolute voltage reference. Black returns only through the shunt and its probe. "
                "Input current includes the reflected load and the exciting branch. High winding is unobserved.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurement", type=Path)
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--frequency-hz", type=float, required=True)
    parser.add_argument("--shunt-ohm", type=float, required=True)
    parser.add_argument("--probe-ohm", type=float, required=True, help="Black probe tip to common")
    parser.add_argument("--probe-pf", type=float, required=True, help="Total black-to-common capacitance")
    parser.add_argument("--white-scale", type=float, required=True, help="Actual volts per indicated white-channel volt")
    parser.add_argument("--low-dcr-ohm", type=float, help="Measured white-to-black DC resistance at test temperature")
    parser.add_argument("--cycles", type=int, default=4)
    args = parser.parse_args()
    try:
        result = run(args.measurement, args.calibration, args.frequency_hz, args.cycles, args.shunt_ohm,
                     args.probe_ohm, args.probe_pf, args.white_scale, args.low_dcr_ohm)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, OSError, ArithmeticError, csv.Error, np.linalg.LinAlgError) as error:
        parser.exit(2, f"Shunt capture error: {error}\n")


if __name__ == "__main__":
    main()
