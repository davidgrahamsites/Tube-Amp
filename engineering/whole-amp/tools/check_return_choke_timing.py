"""Compare the latest modeled shunt command at four independent choke tolerance corners."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from check_return_bridge_pulse import QUIET_V, SIM, hammond_bridge, injected_bridge, run
from check_return_bridge_waveform import FILTER_L, sp


def run_resolved(trial, delay):
    deck, mode, sign, width, nominal_step = trial
    aborted = []
    for step in (nominal_step, nominal_step / 2, nominal_step / 4):
        try:
            result = run((deck, mode, sign, width, step), command_delay_us=delay, newton_iterations=300)
            result.update(requested_step_ns=nominal_step, incomplete_attempts=aborted)
            return result
        except AssertionError as error:
            if "Timestep too small" not in str(error):
                raise
            aborted.append(dict(step_ns=step, message=next(line for line in sp.logs[::-1] if "Timestep too small" in line)))
            sp.cmd("destroy all")
            sp.cmd("remcirc")
    raise RuntimeError((sign, width, aborted))


def replay_choke_faults(sic, diode, delay, *, refine_incomplete=False):
    prior = json.loads((SIM / "return-bridge-pulse.json").read_text())
    for path in (sic, diode):
        assert sha256(path.read_bytes()).hexdigest() in prior["source_sha256"].values()
    healthy = injected_bridge(hammond_bridge(str(sic), str(diode), "active", 10e-6, 1, .2104))
    assert sha256(healthy.encode()).hexdigest() == prior["healthy_control_deck_sha256"]
    corners = list(product((8, 12), repeat=2))
    trials = []
    ordering = []
    for positive, negative in corners:
        deck = healthy
        for node, value in (("p", positive), ("n", negative)):
            element = f"Lfilter{node} leg{node} f{node} "
            assert deck.count(element + str(FILTER_L) + "\n") == 1
            deck = deck.replace(element + str(FILTER_L) + "\n", element + f"{value}u\n")
        for sign, width, step in product((-1, 1), (2.5, 8.), (20, 5)):
            trials.append((deck, "on_fault", sign, width, step))
            ordering.append((positive, negative))
    worker = partial(run, command_delay_us=delay, newton_iterations=300)
    if refine_incomplete:
        worker = partial(run_resolved, delay=delay)
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = [dict(positive_choke_uH=p, negative_choke_uH=n, **row)
                for (p,n),row in zip(ordering,pool.map(worker,trials),strict=True)]
    deltas = []
    for a, b in zip(rows[::2], rows[1::2], strict=True):
        assert a["deck_sha256"] == b["deck_sha256"] and a["quiet"] == b["quiet"]
        deltas.append(abs(a["receiver_peak_motion_V"] - b["receiver_peak_motion_V"]))
    assert max(deltas) < .010
    return rows, max(deltas)


def main(sic, diode):
    paths = [SIM / "return-pulse-qualifier.json", SIM / "return-bridge-pulse.json"]
    timer = json.loads(paths[0].read_text())
    delay, = {row["command_delay_us"] for row in timer["rows"]}
    rows, difference = replay_choke_faults(sic, diode, delay)
    out = dict(checkpoint="CB-396", hardware_verified=False, command_delay_us=delay, quiet_limit_V=QUIET_V,
               source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in [*paths,sic,diode]},
               coil_source="https://www.coilcraft.com/en-us/products/power/high-voltage-inductors/xal/xal7030/xal7030-103/",
               max_step_difference_V=difference, rows=rows,
               scope="Independent endpoints of initial inductance tolerance on both bridge legs. Fixed 680 nF per leg, quiet input and same latched shunt command as CB-392. No hot-bias, real detector or current-limit model.")
    (SIM / "return-choke-timing.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
