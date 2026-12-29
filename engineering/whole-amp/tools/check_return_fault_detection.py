"""Compare transformer-terminal detection with the earliest quiet-receiver violation."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json

import numpy as np

from check_return_bridge_pulse import START_US, QUIET_V, SIM, hammond_bridge, injected_bridge, run
from check_return_equalizer import circuit, measure
from check_return_ideal_correction import PARTIALS, peak

CLOCK_US = 2.5
POST_DETECT_US = .4


def healthy_window(args, case, replay, receipt):
    deck = circuit(args, case)
    assert sha256(deck.encode()).hexdigest() == receipt["front_deck_sha256"]
    data = measure(deck, ["v(tip)", "v(fp)", "v(fn)", "v(signal)", "v(fx_return)"])
    gain = {hz: (v["v(fp)"] - v["v(fn)"]) / v["v(tip)"] for hz, v in data.items()}
    audio = {hz: 1.35 * abs(h) for hz, h in gain.items() if 20 <= hz <= 20000}
    largest = max(audio, key=audio.get)
    for tone in case["tones"]:
        obs = data[tone["Hz"]]
        voltage = 1.35 * abs(obs["v(fx_return)"] / obs["v(tip)"])
        assert abs(voltage - tone["JR1_Vpk"]) < .025
    x = np.asarray(replay["source"]["tip_V"])
    coeff = 2 * np.fft.rfft(x - x.mean())[1:PARTIALS+1] / len(x)
    winding = np.array([gain[5000*k] for k in range(1, PARTIALS+1)]) * coeff
    chips = [data[5000*k]["v(signal)"] / data[5000*k]["v(tip)"] for k in range(1, PARTIALS+1)]
    assert abs(peak(10 * np.asarray(chips) * coeff) - case["clipped"]["drive_Vpk"]) < .002
    count = 16384
    bins = np.zeros(count//2 + 1, dtype=complex)
    bins[1:PARTIALS+1] = winding * count / 2
    waveform = np.fft.irfft(bins, n=count)
    assert abs(max(abs(waveform)) - peak(winding)) < .001
    return dict(sine_points=len(audio), max_sine_Hz=largest, max_sine_Vpk=audio[largest],
                clip_min_V=float(waveform.min()), clip_max_V=float(waveform.max()),
                positive_threshold_V=max(audio[largest], float(waveform.max())),
                negative_threshold_V=min(-audio[largest], float(waveform.min())))


def observe(t, signals, idle, *, window):
    elapsed = t * 1e6 - START_US
    terminal = signals["v(fp)"] - signals["v(fn)"]
    motion = abs(signals["v(fx_return)"] - idle)
    def crossing(values, threshold):
        ids = np.flatnonzero((elapsed >= 0) & (values > threshold))
        if not len(ids):
            return None
        i = ids[0]
        return float(np.interp(threshold, values[i-1:i+1], elapsed[i-1:i+1]))
    high = crossing(terminal, window["positive_threshold_V"])
    low = crossing(-terminal, -window["negative_threshold_V"])
    edges = [value for value in (high, low) if value is not None]
    quiet_time = crossing(motion, QUIET_V)
    assert quiet_time is not None
    first = min(edges) if edges else None
    return dict(winding_positive_crossing_us=high, winding_negative_crossing_us=low,
                first_winding_crossing_us=first, first_quiet_violation_us=quiet_time,
                winding_voltage_at_quiet_limit_V=float(np.interp(quiet_time, elapsed, terminal)),
                detector_lead_us=None if first is None else quiet_time-first)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic", "diode", "model"):
        parser.add_argument(name)
    args = parser.parse_args()
    files = [SIM / name for name in ("return-fixed-equalizer.json", "return-overload-replay.json",
                                      "return-bridge-pulse.json", "1608a-return-drive.json")]
    equalizer, replay, pulse, winding = (json.loads(f.read_text()) for f in files)
    selector = dict(state="active", leakage_low_uH=10., copper_scale=1., magnetizing_basis="from_driven_winding")
    def matching(rows):
        selected, = [r for r in rows if all(r[k] == v for k, v in selector.items())]
        return selected
    # The filter receipt carries the actual transfer; the winding receipt owns the inductance.
    case = dict(**matching(equalizer["rows"]), assumed_low_magnetizing_H=matching(winding["rows"])["assumed_low_magnetizing_H"])
    window = healthy_window(args, case, replay, equalizer)
    print("Healthy low-winding window", window, flush=True)
    healthy = injected_bridge(hammond_bridge(args.sic, args.diode, "active", 10e-6, 1., .2104))
    assert sha256(healthy.encode()).hexdigest() == pulse["healthy_control_deck_sha256"]
    jobs = list(product((-1, 1), (2.5, 8.0)))
    records = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        for step in (20, 5):
            for mode, delay in (("open", 0.), ("on_fault", CLOCK_US), ("on_fault", CLOCK_US+POST_DETECT_US)):
                worker = partial(run, command_delay_us=delay, newton_iterations=300,
                                 observe=partial(observe, window=window) if mode == "open" else None)
                for row in pool.map(worker, [(healthy, mode, sign, width, step) for sign, width in jobs]):
                    row["command_delay_us"] = delay if mode == "on_fault" else None
                    records.append(row)
                    if mode == "open":
                        base, = [s for s in pulse["refined" if step == 5 else "rows"] if
                                 s["mode"] == mode and s["sign"] == row["sign"] and s["width_us"] == row["width_us"]]
                        assert row["deck_sha256"] == base["deck_sha256"]
                        assert abs(row["receiver_peak_motion_V"]-base["receiver_peak_motion_V"]) < .001
    for coarse, fine in zip(records[:12], records[12:]):
        assert coarse["deck_sha256"] == fine["deck_sha256"] and coarse["quiet"] == fine["quiet"]
        assert abs(coarse["receiver_peak_motion_V"] - fine["receiver_peak_motion_V"]) < .01
        if coarse["mode"] == "open":
            assert (coarse["detector_lead_us"] is None) == (fine["detector_lead_us"] is None)
            if coarse["detector_lead_us"] is not None:
                assert abs(coarse["detector_lead_us"] - fine["detector_lead_us"]) < .05
    output = dict(checkpoint="CB-391", hardware_verified=False, source_sha256={f.name:sha256(f.read_bytes()).hexdigest() for f in files},
                  healthy_low_winding=window, carrier_reference_Hz=400000, additional_delay_trial_us=POST_DETECT_US, newton_iteration_limit=300,
                  scope="Quiet pulse on the nominal linear winding at zero playing input. Winding window is the smallest symmetric-sine and asymmetric-clip envelope at the sampled healthy drives, with zero comparator delay and no switching ripple. Clock-based trials impose commands at specified times and assume the fault has already been recognized and latched. A physical timer, cycle discrimination, propagation and tolerances are unverified.", rows=records)
    (SIM / "return-fault-detection.json").write_text(json.dumps(output, indent=2, allow_nan=False)+"\n")
    print(window)


if __name__ == "__main__":
    main()
