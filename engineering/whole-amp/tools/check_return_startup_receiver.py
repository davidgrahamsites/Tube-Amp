"""Retest the four original playing faults that failed, using the falling-edge timer timing."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from check_return_bridge_pulse import SIM
from check_return_playing_shunts import fixture, run


def main(sic, diode):
    timer_path = SIM / "return-timer-startup.json"
    baseline_path = SIM / "return-playing-faults.json"
    shift = json.loads(timer_path.read_text())["added_delay_allocation_ns"]
    baseline = json.loads(baseline_path.read_text())
    failed = [r for r in baseline["runs"] if r["verified"] and not r["passed"]]
    assert len(failed) == 4
    base = fixture(sic, diode)
    with ProcessPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(run, (base,r["phase_deg"],r["polarity"],50,step),
                               width=r["width_us"], command_shift_ns=shift)
                   for r, step in product(failed, (10,5))]
        rows = [future.result() for future in futures]
    checks = []
    for original, coarse, fine in zip(failed, rows[::2], rows[1::2], strict=True):
        def residual(row):
            return next(s["peak_from_here_to_stop_V"] for s in row["samples"] if s["after_command_ns"] == 100)
        limit = baseline["residual_limit_V"]
        delta = abs(residual(coarse)-residual(fine))
        original_peak = original["runs"][-1]["result"]["max_absolute_residual_V"]
        assert delta < .01 and (residual(coarse) <= limit) == (residual(fine) <= limit)
        checks.append(dict(phase_deg=fine["phase_deg"], polarity=fine["polarity"], width_us=fine["width_us"],
                           original_peak_V=original_peak, revised_peak_V=residual(fine), step_difference_V=delta,
                           passed=residual(fine) <= limit))
    result = dict(checkpoint="CB-401", scope="Four prior failures only. Imposed 50 ns full gate edge, 1.52 V peak command, nominal winding, stiff supplies.",
                  hardware_verified=False, command_shift_ns=shift, runs=rows, comparisons=checks,
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                                 (sic,diode,timer_path,baseline_path,Path(__file__),
                                  Path(__file__).with_name("check_return_playing_shunts.py"))})
    (SIM/"return-startup-receiver.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
