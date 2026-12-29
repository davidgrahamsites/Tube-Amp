"""CB-432. Allocate the 3.3 V timing supply and replay simultaneous supply loads."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile, gettempdir

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
RUN_A = .002
HELD_EXTRA_A = .00005
FEED_OHM = 464
SHORT_A = 5.25 / (FEED_OHM * .99)


def budget():
    clocks = json.loads((RESULTS / "return-retimed-echo.json").read_text())["trial"]["rows"]
    hz = max(r["frequency_hz"] for r in clocks)
    v = 3.3 * 1.015
    width = 8 * 165e3 / 50e3 * 1e-6
    # ADI Table 2 at 100% active time. The active allowance below is separate
    # from this typical estimate. OUT switching load is reserved separately.
    each_typ_A = (3.3 * (8*7+4)*1e-12 / width + 3.3/500e3
                  + 2.2/165e3 + 50e-6 + 3.3*(8*5+18)*1e-12/width)
    allocations = dict(clock_A=.00120, clock_DIV_pin_A=4e-6,
                       two_active_timers_A=2*.00024, two_DIV_networks_A=2*v/(.99*1078e3),
                       two_isolator_side2_A=2*31.4e-6, switched_fanout_A=4*30e-12*v*hz,
                       ldo_ground_A=100e-6, other_static_load_A=80e-6)
    assert sum(allocations.values()) < RUN_A
    return dict(allocations=allocations, normal_limit_A=RUN_A,
                calculated_sum_A=sum(allocations.values()), frequency_Hz=hz,
                typical_active_timer_each_A=each_typ_A, feed_ohm=FEED_OHM, feed_tol=.01,
                normal_input_floor_V=4.75-RUN_A*FEED_OHM*1.01,
                empty_branch_upper_A=SHORT_A, held_interface_allowance_A=HELD_EXTRA_A)


def solve(group, i, method, precision):
    if group == "held":
        from check_return_local_loss import FULL_CASES, compare
        jobs = list(product(FULL_CASES, (.007+HELD_EXTRA_A, .009+HELD_EXTRA_A),
                            (4.925, 5.075), (54.4e-6, 81.6e-6)))
        return compare(jobs[i], storage=15e-6)
    if group == "held_control":
        from check_return_local_loss import compare
        return compare(("unheld only", .009+RUN_A, 4.925, 54.4e-6), storage=15e-6)
    from check_return_protection_margin import revised
    from check_return_mode_feed import trial_manifest
    from check_return_hold_charger import UNHELD_SENSE_A
    import screen_envelope
    from unittest.mock import patch

    earlier = json.loads((RESULTS / "return-hold-charger.json").read_text())["groups"]
    ref = earlier["running"][i]
    # Conservatively load the raw branch at a constant current throughout
    # the ripple. Verify the corresponding voltage ceiling against this replay.
    ceiling = min(27., earlier["minimum_loading"][i]["positive_range_V"][1] + 1.)
    if group == "playing":
        extra, raw = RUN_A, .010
    elif group == "empty":
        extra, raw = SHORT_A, ceiling / (820*.99)
    else:
        raise ValueError(group)
    case = trial_manifest()[3]["mode_load"][i]
    original = screen_envelope.spice.load
    def integrate(deck):
        token = "reltol=1e-9 abstol=1e-13 vntol=1e-10"
        assert deck.count(token) == 1
        return original(deck.replace(token, precision))
    with patch.object(screen_envelope.spice, "load", integrate):
        row = revised(case, ref["audio_A"], .120, method,
                      held_A=UNHELD_SENSE_A+extra, raw_positive_A=raw)
    assert abs(row["load_A"]["IP"] - ref["load_A"]["IP"] - extra - raw + .010) < 1e-6
    assert row["positive_range_V"][1] < ceiling
    return dict(row, index=i, precision=precision, raw_ceiling_V=ceiling,
                raw_charger_A=raw, extra_U5_A=extra)


def cached(job, folder):
    group, i, method = job
    output = folder / f"{group}-{i}-{method}.json"
    if output.is_file():
        return json.loads(output.read_text())
    attempts = []
    for precision in ("reltol=1e-7 abstol=1e-11 vntol=1e-8",
                      "reltol=1e-8 abstol=1e-12 vntol=1e-9",
                      "reltol=1e-9 abstol=1e-13 vntol=1e-10"):
        cmd = [sys.executable, __file__, "--row", group, str(i), method, precision]
        try:
            process = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired:
            attempts.append("integration exceeded 90 seconds")
            continue
        if process.returncode:
            attempts.append(process.stderr[-380:])
            continue
        row = json.loads(process.stdout)
        if attempts:
            row["earlier_attempts"] = attempts
        with NamedTemporaryFile(mode="w", dir=folder, delete=False) as tmp:
            json.dump(row, tmp, allow_nan=False)
        Path(tmp.name).replace(output)
        return row
    raise RuntimeError((job, attempts))


def main(sheets):
    from check_return_mode_feed import trial_manifest
    from check_return_protection_feed import summarize
    references = [RESULTS / f"return-{name}.json" for name in
                  ("local-loss","hold-charger","retimed-echo","protection-margin")]
    sources = sorted(set([*HERE.glob("*.py"), *(HERE.parent.parent/"tools").glob("*.py"),
                          *references, *trial_manifest()[0], *sheets]))
    hashes = {str(p.relative_to(HERE.parents[3])) if p.is_relative_to(HERE.parents[3])
              else p.name: sha256(p.read_bytes()).hexdigest() for p in sources}
    folder = Path(gettempdir()) / "renegade-cb432" / sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    groups = {name: [None]*n for name,n in (("playing",72),("empty",72),("held",40),("held_control",1))}
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = {pool.submit(cached,(g,i,"gear"),folder):(g,i) for g,rows in groups.items() for i in range(len(rows))}
        for n, f in enumerate(as_completed(jobs),1):
            g,i = jobs[f]
            groups[g][i] = f.result()
            if n%12==0: print(f"{n}/{len(jobs)} cases",flush=True)
        cross = []
        for g in ("playing","empty"):
            rows = groups[g]
            indices = {min(range(len(rows)),key=lambda i:rows[i][k]) for k in ("U4_min_V","U5_min_V")}
            indices.add(max(range(len(rows)), key=lambda i:max(rows[i]["junction_C"].values())))
            futures = [(i, pool.submit(cached,(g,i,"trap_half"),folder)) for i in sorted(indices)]
            for i,f in futures:
                r=f.result()
                deltas = [abs(rows[i][k]-r[k]) for k in ("U4_min_V","U5_min_V")]
                assert max(deltas) < .005 and r["checks"] == rows[i]["checks"]
                assert max(abs(v-r["junction_C"][k]) for k,v in rows[i]["junction_C"].items()) < .01
                cross.append(dict(group=g,index=i,row=r))
    held=groups["held"]
    record = dict(checkpoint="CB-432", hardware_verified=False, budget=budget(),
                  supply={g:summarize(groups[g]) for g in ("playing","empty")},
                  held=dict(passed=sum(r["passed"] for r in held), cases=len(held),
                            min_after_mute_V=min(r["fine"]["lower_after_mute_V"] for r in held),
                            max_running_raw_A=max(r["fine"]["max_run_raw_A"] for r in held)),
                  rows=groups, integration_checks=cross, source_sha256=hashes,
                  scope="Conditional allocation at the 5 V feed, one proposed common 3.3 V domain. Rectifier results are settled ripple with constant endpoint loads. Held CB-411 supervisor uses 100 us delay, ideal latch and a 12 mA total pass-open stress. A separate physical veto for 3.3 V loss, control translation/backfeed, supply ramp and gate delay remain open.")
    (RESULTS/"return-clock-power.json").write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    print(record["supply"], record["held"],flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--row",nargs=4)
    parser.add_argument("sheets",nargs="*",type=Path)
    args=parser.parse_args()
    if args.row:
        g,i,m,p=args.row
        print(json.dumps(solve(g,int(i),m,p),allow_nan=False))
    else:
        if len(args.sheets)!=4:
            parser.error("supply the LTC6900, LTC6993, ISO7041 and TLV755P datasheets")
        main(args.sheets)
