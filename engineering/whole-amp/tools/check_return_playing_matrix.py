"""Replay strong-signal faults at two numerical resolutions with the same bridge history."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from check_return_playing_fault import evaluate
from return_playing_stimulus import conditions, fixture
from check_return_bridge_pulse import SIM

DRIVE_VPK = 1.52
PREFAULT_CYCLES = 12
TAIL_US = 55.
METHOD = "gear"
STEPS_NS = (20, 10)
CASES = list(product((0, 90, 180, 270), (-1, 1), (2.5, 8.)))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run_case(base, case, step):
    try:
        row = evaluate(base, *case, step, tail=TAIL_US, onset_cycles=PREFAULT_CYCLES,
                       method=METHOD, amplitude=DRIVE_VPK)
        return {"result": row}
    except (RuntimeError, AssertionError) as error:
        return {"incomplete": str(error)}


def store(path, data):
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    pending.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic", type=Path)
    parser.add_argument("diode", type=Path)
    parser.add_argument("--scratch", type=Path, help="Resume completed rows from this directory")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    base = fixture(args.sic, args.diode)
    folder = Path(__file__).resolve().parent
    inputs = {p.name: digest(p) for p in (
        args.sic, args.diode, Path(__file__), folder/"check_return_playing_fault.py",
        folder/"return_playing_stimulus.py", folder/"check_return_bridge_detector.py",
        SIM/"return-fixed-equalizer.json", SIM/"return-detector-inputs.json")}
    inputs["healthy_deck"] = sha256(base.encode()).hexdigest()
    signature = sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    controls, timer = conditions()
    low, high = controls["range_Vpk"]
    def run_trials(pool, scratch, requests):
        jobs = {}
        for case, step in requests:
            name = "_".join(map(str, (*case, step)))
            path = scratch / f"{signature[:16]}_{name}.json"
            if path.exists():
                data = json.loads(path.read_text())
                if "result" in data:
                    rows[case, step] = data
                    continue
            jobs[pool.submit(run_case, base, case, step)] = case, step, path
        for done in as_completed(jobs):
            case, step, path = jobs[done]
            data = done.result()
            store(path, data)
            rows[case, step] = data
            print(case, step, data.get("result", {}).get("max_absolute_residual_V",
                                                        data.get("incomplete")), flush=True)

    def compare_pair(case):
        available = [trial["result"] for (candidate, _), trial in rows.items()
                     if candidate == case and "result" in trial]
        available.sort(key=lambda row: row["requested_step_ns"])
        if len(available) < 2:
            return {"verified": False}
        a, b = available[:2]
        diff = abs(a["max_absolute_residual_V"] - b["max_absolute_residual_V"])
        level_ok = all(low <= row["prefault_fundamental_Vpk"] <= high for row in (a, b))
        verified = level_ok and diff <= .010 and a["PASS_residual"] == b["PASS_residual"]
        result = dict(peak_step_difference_V=diff, level_in_range=level_ok, verified=verified,
                      comparison_steps_ns=[b["requested_step_ns"], a["requested_step_ns"]])
        if verified:
            result["passed"] = a["PASS_residual"]
        return result

    rows = {}
    with TemporaryDirectory() as tmp:
        scratch = args.scratch or Path(tmp)
        scratch.mkdir(exist_ok=True, parents=True)
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            run_trials(pool, scratch, product(CASES, STEPS_NS))
            for step in (5, 2.5):
                pending = [(case, step) for case in CASES if not compare_pair(case)["verified"]]
                run_trials(pool, scratch, pending)
    report = []
    for case in CASES:
        runs = [rows[case, step] for step in (*STEPS_NS, 5, 2.5) if (case, step) in rows]
        report.append(dict(phase_deg=case[0], polarity=case[1], width_us=case[2], runs=runs,
                           **compare_pair(case)))
    result = dict(checkpoint="CB-399", source_sha256=inputs, hardware_verified=False,
                  command_Vpk=DRIVE_VPK, original_command_Vpk=controls["drive_Vpk"],
                  receiver_fundamental_range_Vpk=[low, high], prefault_cycles=PREFAULT_CYCLES,
                  observation_after_onset_us=TAIL_US, residual_limit_V=1., maximum_step_difference_V=.010,
                  timer_latest_ns=timer["latest_timer_ns"], runs=report,
                  verified=sum(bool(r.get("verified")) for r in report),
                  passed=sum(bool(r.get("passed")) for r in report))
    store(SIM/"return-playing-faults.json", result)


if __name__ == "__main__":
    main()
