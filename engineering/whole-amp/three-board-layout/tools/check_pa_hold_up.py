"""Measure PA340 feedback charge and input limits during imposed supply collapse."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import check_pa_input_clamps as pa

CIRCUITS = (("shared", 0), ("pin_only", 0), ("upstream", 0.1), ("upstream", 1), ("local_bias", 1))


def measure(args):
    models, circuit, hold_uF, fall_us, corner = args
    deck = pa.build((*models, True, 2, "both", 320, 0))
    assert ".temp 85" in deck.splitlines()
    deck = pa.capacitor_corner(deck, 10, corner, 22 * (1 + corner * 0.1), 267, 0.02515)
    end = 0.001 + fall_us * 1e-6
    ramp = f"PWL(0 320 1m 320 {end:.9f} 0)"
    source = "VREC supply 0 PWL(0 320 1m 320 2m 0)"
    bridge = "VHV8 supply chiprail8 0"
    if circuit == "pin_only":
        deck = pa.replace_line(deck, source, "VREC supply 0 320")
        deck = pa.replace_line(deck, bridge, f"VHV8 chiprail8 0 {ramp}")
    else:
        deck = pa.replace_line(deck, source, f"VREC supply 0 {ramp}")
    if hold_uF:
        deck = pa.replace_line(deck, bridge, f"DBLOCK supply chiprail8 DI_US1G\nCHOLD chiprail8 0 {hold_uF}u")
    if circuit == "local_bias":
        divider, = [line for line in deck.splitlines() if line.startswith("RB1 supply tap ")]
        deck = pa.replace_line(deck, divider, divider.replace("supply", "chiprail8"))
    stop = 0.175 if hold_uF else 0.008
    max_step = 0.5e-6 if fall_us == 8 else 12.5e-6
    sp = pa.pedal.gain.sp
    sp.load(deck)
    names = ("plus", "minus", "supply", "chiprail8", "cap_internal", "fx_return")
    sp.cmd("save " + " ".join(f"v({name})" for name in names))
    sp.cmd(f"tran 5u {stop} 0 {max_step}")
    time = np.array(sp.vector("time"))
    assert time[-1] >= stop * (1-1e-8) and np.all(np.diff(time) > 0)
    plus, minus, supply, rail, feedback, receiver = [np.array(sp.vector(f"v({name})")) for name in names]
    assert all(np.isfinite(v).all() for v in (plus, minus, supply, rail, feedback, receiver))
    assert rail[0] > 315 and abs((rail if circuit == "pin_only" else supply)[-1]) < 0.001
    # The 55 mV injected offset is internal. Use the external terminals to measure input stress.
    cm = (plus + minus) / 2
    excess = cm - rail
    peak = np.argmax(excess)
    powered = rail >= 20
    def value(x):
        return round(float(x), 6)
    result = dict(circuit=circuit, hold_uF=hold_uF, fall_us=fall_us, corner=corner,
                  feedback_uF=value(22*(1+corner*.1)), deck_sha256=sha256(deck.encode()).hexdigest(),
                  stop_ms=stop*1000, max_step_us=value(max_step*1e6),
                  initial_feedback_V=value(feedback[0]), max_abs_feedback_V=value(max(abs(feedback))),
                  rail_at_end_of_fall_V=value(np.interp(end,time,rail)), final_rail_V=value(rail[-1]),
                  max_CM_above_rail_V=value(excess[peak]), rail_at_peak_excess_V=value(rail[peak]),
                  max_CM_above_rail_when_supply_at_least_20V=value(max(excess[powered])),
                  min_CM_V=value(min(cm)), max_abs_differential_V=value(max(abs(plus-minus))),
                  max_receiver_change_V=value(max(abs(receiver-receiver[0]))),
                  max_diode_reverse_V=value(max(rail-supply)) if hold_uF else None)
    sp.cmd("destroy all")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for model in ("sic", "us1g", "bav199"):
        parser.add_argument(model, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    models = (args.sic, args.us1g, args.bav199)
    jobs = [(models, circuit, hold, fall, corner) for (circuit, hold), fall, corner
            in product(CIRCUITS, (8, 1000), (-1, 1))]
    with ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as executor:
        rows = list(executor.map(measure, jobs))
    results = dict(checkpoint="CB-182", temperature_C=85, stimulus="Silent pedal. Charged 320 V operating point; imposed linear PA feed or pin fall. Both 15 V supplies stay powered.",
                   model_hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in models},
                   limits="Absolute common mode between the instantaneous rails. Differential ±16 V. Minimum operating supply span 20 V; powered-down results cannot qualify silicon.",
                   sources=["https://www.apexanalog.com/resources/products/pa340u.pdf","https://www.diodes.com/datasheet/download/US1G.pdf"],
                   rows=rows)
    args.output.write_text(json.dumps(results,indent=2)+"\n")
