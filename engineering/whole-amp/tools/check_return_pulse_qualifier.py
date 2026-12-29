"""Screen a bridge pulse timer against healthy BD modulation and four imposed faults."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json

import numpy as np

from check_return_bridge_pulse import EDGE_US, QUIET_V, SIM, hammond_bridge, injected_bridge, run
from check_return_equalizer import GAIN, circuit, measure
from check_return_ideal_correction import PARTIALS, peak

# 15 V averaged bridge. Carrier limits are specified by TI at 25 °C.
RAIL_V = 15.
CARRIER_KHZ = (376, 400, 424)
TIMER_R_KOHM = 100.
R_ERROR = .01
TIMER_ERROR = .062
# Half-rail recognition on a linear fault edge, then a trial external electronics budget.
EDGE_THRESHOLD_V = 7.5
LOGIC_ALLOWANCE_US = .100


def bridge_demand(args, case, fixed, replay):
    deck = circuit(args, case)
    assert sha256(deck.encode()).hexdigest() == fixed["front_deck_sha256"]
    data = measure(deck, ["v(signal)", "v(tip)"])
    gain = {hz: GAIN * d["v(signal)"] / d["v(tip)"] for hz, d in data.items()}
    sine = {hz: 1.35 * abs(g) for hz, g in gain.items() if 20 <= hz <= 20000}
    ref, = [r for r in fixed["rows"] if r["state"] == "active" and r["clean_and_drive_fit"]]
    for tone in ref["tones"]:
        assert abs(sine[tone["Hz"]] - tone["drive_Vpk"]) < .002
    x = np.asarray(replay["source"]["tip_V"])
    coeff = 2 * np.fft.rfft(x - x.mean())[1:PARTIALS + 1] / len(x)
    clipped = peak(coeff * [gain[5000 * k] for k in range(1, PARTIALS + 1)])
    assert abs(clipped - ref["clipped"]["drive_Vpk"]) < .002
    top = max(sine, key=sine.get)
    return dict(sine_points=len(sine), sine_peak_V=sine[top], sine_frequency_Hz=top, clip_peak_V=clipped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic", "diode", "model"):
        parser.add_argument(name)
    args = parser.parse_args()
    paths = [SIM / f for f in ("1608a-return-drive.json", "return-fixed-equalizer.json",
                               "return-overload-replay.json", "return-fault-detection.json",
                               "return-bridge-pulse.json")]
    winding, fixed, replay, timing, pulse = (json.loads(p.read_text()) for p in paths)
    case, = [c for c in winding["rows"] if (c["state"], c["leakage_low_uH"], c["copper_scale"], c["magnetizing_basis"])
             == ("active", 10, 1, "from_driven_winding")]
    levels = bridge_demand(args, case, fixed, replay)
    max_demand = max(levels["sine_peak_V"], levels["clip_peak_V"])
    modulation = max_demand / RAIL_V
    assert 0 < modulation < 1

    # Sum of differential high time is m*T in one sample-held, centered BD cycle.
    # For |m| < 1 the neutral intervals at the cycle boundary separate adjacent pulses.
    envelope = []
    for khz in CARRIER_KHZ:
        period = 1000 / khz
        envelope.append(dict(carrier_kHz=khz, period_us=period, differential_sum_us=modulation * period,
                             centered_lobe_us=modulation * period / 2,
                             centered_neutral_gap_us=(1 - modulation) * period / 2))
    target = TIMER_R_KOHM / 50.
    shortest = target * (1 - TIMER_ERROR) * (1 - R_ERROR)
    longest = target * (1 + TIMER_ERROR) * (1 + R_ERROR)
    half_edge = EDGE_US * EDGE_THRESHOLD_V / RAIL_V
    max_width = max(r["differential_sum_us"] for r in envelope)
    assert max_width < shortest and longest < 2.5
    allocations = dict(nominal_delay_us=target, earliest_timer_us=shortest, latest_timer_us=longest,
                       healthy_width_margin_us=shortest-max_width, edge_recognition_us=half_edge,
                       external_logic_trial_us=LOGIC_ALLOWANCE_US,
                       delay_left_before_2p5_us=2.5-half_edge-longest)
    # Reproduce the previously imposed pulse, then command the same two shunts at
    # the timer's late endpoint. Downstream latching after detection remains assumed.
    command = half_edge + longest + LOGIC_ALLOWANCE_US
    healthy = injected_bridge(hammond_bridge(args.sic, args.diode, "active", 10e-6, 1, .2104))
    assert sha256(healthy.encode()).hexdigest() == pulse["healthy_control_deck_sha256"]
    assert all(r["quiet"] for r in timing["rows"] if r["command_delay_us"] == 2.5)
    records = []
    jobs = list(product((-1, 1), (2.5, 8.)))
    worker = partial(run, command_delay_us=command, newton_iterations=300)
    with ProcessPoolExecutor(max_workers=3) as pool:
        for step in (20, 5):
            values = pool.map(worker, [(healthy, "on_fault", sign, width, step) for sign, width in jobs])
            for row in values:
                row["command_delay_us"] = command
                row["timer_input_high_us"] = row["width_us"]  # Equal threshold-crossing offsets on both edges.
                row["timer_output_before_input_falls_us"] = row["width_us"] - longest
                records.append(row)
    for coarse, fine in zip(records[:4], records[4:]):
        assert (coarse["sign"],coarse["width_us"],coarse["deck_sha256"]) == (fine["sign"],fine["width_us"],fine["deck_sha256"])
        assert coarse["quiet"] == fine["quiet"] and abs(coarse["receiver_peak_motion_V"]-fine["receiver_peak_motion_V"]) < .01
    result = dict(checkpoint="CB-392", hardware_verified=False, source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
                  sources=["https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf",
                           "https://www.analog.com/media/en/technical-documentation/data-sheets/LTC6994-1-6994-2.pdf"],
                  bridge_peak_demand=levels, supply_V=RAIL_V, healthy_modulation_fraction=modulation,
                  timing_resistance_kohm=TIMER_R_KOHM, resistance_fraction=R_ERROR, timer_fraction=TIMER_ERROR,
                  clock_cases=envelope, timer=allocations, quiet_limit_V=QUIET_V, rows=records,
                  scope="Centered sample-held BD modulation, nominal 15 V, 25 C carrier limits, selected 97 sines and one clipped input. "
                        "LTC6994-1 I grade DIVCODE 0 timing arithmetic. Trial ideal half-rail assertion and 100 ns external delay. "
                        "Faults are imposed at zero input. Front end, reset gap recognition, latch, isolated gate drive, startup, "
                        "component spread, low-idle mode, loss and actual silicon behavior remain unverified.")
    (SIM/"return-pulse-qualifier.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(levels, envelope, allocations, flush=True)


if __name__ == "__main__":
    main()
