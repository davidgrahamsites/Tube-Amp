"""Complete the CB-401 gate-command replay across all CB-399 playing faults."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from check_return_bridge_pulse import SIM
from check_return_playing_matrix import CASES, DRIVE_VPK, digest, store
from check_return_playing_shunts import fixture, gate_deck, run

STEPS_NS = (10, 5)
RISE_NS = 50


def key(row):
    return row["phase_deg"], row["polarity"], row["width_us"]


def peak(row):
    return next(s["peak_from_here_to_stop_V"] for s in row["samples"] if s["after_command_ns"] == 100)


def comparison(case, rows, prior, limit):
    coarse, fine = rows
    assert [r["step_ns"] for r in rows] == list(STEPS_NS)
    assert all(key(r) == case and r["command_rise_ns"] == RISE_NS for r in rows)
    assert all(r["deck_sha256"] == fine["deck_sha256"] for r in rows)
    difference = abs(peak(fine) - peak(coarse))
    agreement = difference < .01 and (peak(coarse) <= limit) == (peak(fine) <= limit)
    return dict(phase_deg=case[0], polarity=case[1], width_us=case[2], peak_V=peak(fine),
                original_peak_V=prior["runs"][-1]["result"]["max_absolute_residual_V"],
                step_difference_V=difference, verified=agreement, passed=agreement and peak(fine) <= limit)


def main(sic, diode, scratch):
    base = fixture(sic, diode)
    timer = SIM / "return-timer-startup.json"
    baseline = SIM / "return-playing-faults.json"
    seed = SIM / "return-startup-receiver.json"
    old, cb401 = (json.loads(p.read_text()) for p in (baseline, seed))
    shift = json.loads(timer.read_text())["added_delay_allocation_ns"]
    assert cb401["command_shift_ns"] == shift and old["command_Vpk"] == DRIVE_VPK
    files = [sic, diode, timer, baseline, seed, Path(__file__)] + [
        Path(__file__).with_name(name) for name in ("check_return_playing_shunts.py", "return_playing_stimulus.py",
                                                    "check_return_bridge_detector.py", "check_return_playing_matrix.py")]
    hashes = {p.name:digest(p) for p in files}
    for p in (sic, diode, timer, baseline, Path(__file__).with_name("check_return_playing_shunts.py")):
        assert hashes[p.name] == cb401["source_sha256"][p.name]
    previous = {key(r):r for r in old["runs"]}
    assert set(previous) == set(CASES) and all(r["verified"] and r["level_in_range"] for r in previous.values())
    rows = {}
    seed_keys = set()
    jobs = []
    for case in CASES:
        deck, _, stop = gate_deck(base, *case, RISE_NS, shift)
        expected = sha256(deck.encode()).hexdigest()
        for step in STEPS_NS:
            k = (*case, step)
            cached = scratch / f"{expected}-{step}ns.json"
            historical = [r for r in cb401["runs"] if key(r) == case and r["step_ns"] == step]
            if historical:
                row, = historical
                seed_keys.add(case)
            elif cached.exists():
                row = json.loads(cached.read_text())
            else:
                jobs.append((k, cached, expected, stop))
                continue
            assert row["deck_sha256"] == expected and row["reached_us"] >= stop - 1e-6
            assert key(row) == case and row["step_ns"] == step and row["command_shift_ns"] == shift
            rows[k] = row
    assert len(seed_keys) == 4
    print(f"Validated {len(seed_keys)} historical case pairs", flush=True)
    scratch.mkdir(exist_ok=True, parents=True)
    def completed():
        return [comparison(c,[rows[(*c,s)] for s in STEPS_NS],previous[c],old["residual_limit_V"])
                for c in CASES if all((*c,s) in rows for s in STEPS_NS)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        tasks = {pool.submit(run, (base,k[0],k[1],RISE_NS,k[3]),width=k[2],command_shift_ns=shift):
                 (k, path, expected, stop) for k,path,expected,stop in jobs}
        for task in as_completed(tasks):
            k,path,expected,stop = tasks[task]
            row = task.result()
            assert row["deck_sha256"] == expected and row["reached_us"] >= stop - 1e-6
            store(path,row)
            rows[k] = row
            if all((*k[:3],s) in rows for s in STEPS_NS):
                results = completed()
                print(f"{len(results)} case pairs checked, {sum(r['passed'] for r in results)} passed", flush=True)
    results = completed()
    assert len(results)==16 and all(r["verified"] for r in results)
    out = dict(checkpoint="CB-404", hardware_verified=False, source_sha256=hashes,
               scope="Matched pre-fault switching drive at 1.52 V peak, nominal winding, powered detector allocation, stiff floating supplies, simultaneous imposed 50 ns gate commands. Maximum absolute receiver voltage from 100 ns after command through the end of the original 55 us window after onset.",
               command_shift_ns=shift, rise_ns=RISE_NS, residual_limit_V=old["residual_limit_V"], steps_ns=STEPS_NS,
               historical_pairs=len(seed_keys), new_pairs=len(results)-len(seed_keys), verified=sum(r["verified"] for r in results),
               passed=sum(r["passed"] for r in results), comparisons=results,
               runs=[rows[(*case,step)] for case,step in product(CASES,STEPS_NS)])
    store(SIM/"return-revised-playing-faults.json",out)


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    for name in ("sic", "diode", "scratch"):
        parser.add_argument(name, type=Path)
    args=parser.parse_args()
    main(args.sic,args.diode,args.scratch)
