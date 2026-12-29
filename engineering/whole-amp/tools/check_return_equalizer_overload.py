"""Replay the saved clipped pedal waveform into the original and trial equalizers."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_return_bridge_waveform import LEG_R, SIM, change, sp
from check_return_equalizer import MODEL_SHA
from check_return_equalizer_trim import assemble

CYCLES = 32
REFERENCE = SIM / "return-overload-replay.json"


def clipped_source(samples, hz):
    points = []
    for index in range(CYCLES * len(samples) + 1):
        cycle = index / len(samples)
        value = samples[index % len(samples)] * min(cycle / 2, 1)
        points.append(f"{cycle/hz:.12g} {value:.10g}")
    lines = ["+ " + " ".join(points[i:i+8]) for i in range(0, len(points), 8)]
    return "VINPUT pedal 0 PWL(\n" + "\n".join(lines) + "\n+ )"


def transient(job):
    args, cap, subdivisions = job
    reference = json.loads(REFERENCE.read_text())
    saved_source = reference["source"]
    samples = np.array(saved_source["tip_V"])
    hz = saved_source["hz"]
    stop = CYCLES / hz
    step = 1 / (subdivisions * hz)
    deck = change(assemble(args, cap), "VINPUT pedal 0 DC 0 AC 1", clipped_source(samples, hz))
    # The recorded voltage is at the tip. Impose that same physical node voltage.
    deck = change(deck, "Rpedal pedal tip 100", "VtipFixture pedal tip 0")
    for leg, gain in (("p", 5), ("n", -5)):
        deck = change(deck, f"Esrc{leg} src{leg} 0 signal 0 {gain}",
                      f"Bsrc{leg} src{leg} 0 V=7.5+({gain})*v(signal)")
    nodes = ("tip", "srcp", "srcn", "legp", "legn", "fx_return")
    sp.load(deck)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save " + " ".join(f"v({node})" for node in nodes))
        sp.cmd(f"tran {step:.12g} {stop:.12g} {(CYCLES-3)/hz:.12g} {step:.12g}")
        t = np.array(sp.vector("time"))
        assert len(t) and t[-1] >= stop-1e-12, (cap, subdivisions, sp.logs[-5:])
        waves = {node: np.array(sp.vector(f"v({node})")) for node in nodes}
        assert all(np.isfinite(wave).all() for wave in waves.values())
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    grid = (CYCLES - 1 + np.arange(len(samples))/len(samples)) / hz
    receiver = np.interp(grid, t, waves["fx_return"])
    previous = np.interp(grid - 1/hz, t, waves["fx_return"])
    actual_tip = np.interp(grid, t, waves["tip"])
    assert np.max(abs(actual_tip-samples)) < .001
    x = (CYCLES - 1 + np.arange(8192)/8192) / hz
    legs = {k: np.interp(x, t, waves[k]) for k in ("srcp","srcn","legp","legn")}
    bridge_watts = sum(legs["src"+k]*(legs["src"+k]-legs["leg"+k])/LEG_R for k in ("p","n"))
    comparisons = []
    for r in reference["rows"]:
        if r["scale"] == 1 and r["steps"] == 384:
            target = np.array(r["wave_V"]["fx_return"])
            error = receiver - target
            comparisons.append(dict(rail_V=r["rail_V"], corner=r["corner"],
                                    normalized_RMS_error_pct=100*np.linalg.norm(error)/np.linalg.norm(target)))
    assert len(comparisons) == 4
    return dict(stage1_feedback_cap_pF=cap, steps_per_cycle=subdivisions,
                deck_sha256=sha256(deck.encode()).hexdigest(), completed_s=float(t[-1]),
                last_cycle_delta_V=float(max(abs(receiver-previous))),
                receiver_samples_V=receiver.tolist(), tip_max_error_V=float(max(abs(actual_tip-samples))),
                bridge_peak_V=float(max(abs(legs["srcp"]-legs["srcn"]))),
                average_bridge_real_output_W=float(np.mean(bridge_watts)), comparisons=comparisons)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("sic", "diode", "model"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    assert sha256(args.model.read_bytes()).hexdigest() == MODEL_SHA
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(transient, [(args, cap, steps) for cap in (82, 91) for steps in (384, 768)]))
    deltas = {}
    for cap in (82, 91):
        low, high = [r for r in rows if r["stage1_feedback_cap_pF"] == cap]
        delta = max(abs(np.array(low["receiver_samples_V"])-np.array(high["receiver_samples_V"])))
        deltas[cap] = float(delta)
    result = dict(checkpoint="CB-400", hardware_verified=False, cycles=CYCLES, source_hz=5000,
                  scope="Same recorded jack-tip voltage and phase grid. Ideal averaged bridge at 15 V, nominal winding. Normalized RMS waveform error includes DC.",
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                                 (REFERENCE,args.sic,args.diode,args.model,Path(__file__))},
                  step_comparison_peak_difference_V=deltas, rows=rows)
    (SIM/"return-equalizer-overload.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
