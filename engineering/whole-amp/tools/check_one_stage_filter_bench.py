"""Predict the unconnected one-stage filter's bench readings with the TI TLV9152 model."""
import argparse
from cmath import phase
from hashlib import sha256
import json
from math import degrees, log10, pi
from pathlib import Path

from check_mable_filter_trial import LOWPASS
from check_return_equalizer import MODEL_SHA, SOURCE
import spice_runtime as sp


FREQUENCIES = (82.4, 1000, 10000)
OUT = Path(__file__).resolve().parents[1] / "simulation" / "one-stage-filter-bench.json"


def ideal_transfer(hz):
    """Independent nodal solution for nominal components and two ideal followers."""
    s = 2j * pi * hz
    r1, r2, feedback_cap, shunt_cap = 5490, 10000, 1.5e-9, 820e-12
    series_z = 43200 + 1 / (s * 2.2e-6)
    pad_per_out = 1 + s * shunt_cap * (r1 + r2) + s**2 * r1 * r2 * shunt_cap * feedback_cap
    filter_in_amps_per_out_volt = s * shunt_cap * (1 + s * r2 * feedback_cap)
    return 1 / (pad_per_out * (1 + series_z / 5110) + series_z * filter_in_amps_per_out_volt)


def calculate(model):
    model = model.resolve()
    if sha256(model.read_bytes()).hexdigest() != MODEL_SHA:
        raise ValueError("The supplied file is not the authenticated TI TLV9152 model.")
    filter_netlist, bridge_cap = LOWPASS.rsplit("\n", 1)
    if bridge_cap != "Ceqchip eq2_out signal 1.5u":
        raise ValueError("Recheck the standalone output boundary in the CB-495 netlist.")
    circuit = f"""Standalone single-stage filter
Vrail pos15 0 DC 15
Vinput low 0 DC 0 AC 1
Cdec eqv 0 100n
Rprobe eq2_out 0 10meg
Cprobe eq2_out 0 12p
{filter_netlist}
.include "{model}"
.temp 25
.end"""
    sp.load(circuit)
    try:
        sp.cmd("op")
        dc = {node: sp.vector(f"v({node})")[0] for node in ("eqref", "eqmid", "eq2_out")}
        readings = []
        for hz in FREQUENCIES:
            sp.cmd(f"ac lin 1 {hz} {hz}")
            transfer = sp.vector("v(eq2_out)")[0] / sp.vector("v(low)")[0]
            gain, ideal = abs(transfer), abs(ideal_transfer(hz))
            delta_db = 20 * log10(gain / ideal)
            if abs(delta_db) > 0.05:
                raise ValueError(f"Review the model and independent nominal RC solution at {hz} Hz.")
            readings.append(dict(frequency_Hz=hz, output_AC_mVrms=1000 * gain,
                                 gain_dB=20 * log10(gain), phase_deg=degrees(phase(transfer)),
                                 ideal_follower_mVrms=1000 * ideal, model_minus_ideal_dB=delta_db))
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    return {
        "checkpoint": "CB-496", "hardware_verified": False,
        "scope": "Standalone one-stage equalizer with no EVM, return buffer, bridge, output coupling capacitor or transformer connected.",
        "setup": {
            "source": "Sine source, zero DC offset. Set CH1 to 1.000 Vrms on the source-side lead of the 2.2 µF input film capacitor at each frequency. Use the voltage measured there; a generator display calibrated for a 50 Ω load can differ.",
            "supply": "15.0 V between TLV9152IDR pins 8 (+) and 4 (ground). Fit the local 100 nF ceramic directly between these pins. The two 22 kΩ resistors divide this rail. Put the positive terminal of the 47 µF bypass at their junction.",
            "chip_top_view": "U1A pin 3 is the filter noninverting input. Join pin 2 to output pin 1. U1B pin 5 reads the 22 kΩ divider. Join pin 6 to output pin 7 for buffered MID. The 820 pF branch returns to pin 7.",
            "scope": "CH2 tip on pin 1. Reference CH1, CH2 and source return to circuit ground at pin 4. Leave the 7.5 V MID as a signal node. Model output-probe load is 10 MΩ in parallel with 12 pF. Use a high-impedance probe. Use DC coupling to see the output bias, then measure AC RMS relative to the mean over whole cycles.",
            "nominal_temperature_C": 25, "input_AC_Vrms_at_each_frequency": 1.0,
            "CH2_model_probe_resistance_ohm": 10000000, "CH2_model_probe_capacitance_pF": 12,
        },
        "nominal_DC_V": {"divider_pin5": dc["eqref"], "buffered_mid_pin7": dc["eqmid"], "output_pin1": dc["eq2_out"]},
        "readings": readings,
        "limits": "The voltage table scales the simulated AC transfer by the measured 1.000 Vrms. Values use nominal components and a low-impedance source held at CH1. They are diagnostic reference readings. Physical tolerances, probe capacitance, meter bandwidth and measured offsets determine the observed values. The DC numbers are typical model predictions, not acceptance thresholds. AC linearization does not measure distortion, clipping or stability.",
        "sources": {
            "circuit": "engineering/whole-amp/tools/check_mable_filter_trial.py, LOWPASS with Ceqchip omitted",
            "standalone_circuit_sha256": sha256(filter_netlist.encode()).hexdigest(),
            "TI_model": SOURCE, "TLV9152_model_sha256": MODEL_SHA,
            "TI_SOIC8_pinout": "https://www.ti.com/lit/ds/symlink/tlv9152.pdf#page=6",
            "parts": "engineering/component-selection/current-build/passive-return-trial-parts.json",
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="Path to the authenticated TI TLV9152 model file.")
    record = calculate(parser.parse_args().model)
    OUT.write_text(json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    for row in record["readings"]:
        print(f"{row['frequency_Hz']:g} Hz: {row['output_AC_mVrms']:.3f} mV RMS")
