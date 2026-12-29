"""CB-434. Replay the raw supply with stronger input pulldowns during play."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import check_return_hold_charger as charger
from check_return_clock_power import RESULTS
from check_return_protection_feed import summarize

RUN_A = .00220
RAW_BASE_A, GATE_W = charger.GROUPS["running"]


def run_case(index, method):
    failures = []
    with patch.dict(charger.GROUPS, running=(RAW_BASE_A + RUN_A, GATE_W)):
        for precision in ("standard", "refined", "tight"):
            try:
                row = charger.evaluate_index("running", index, method, precision)
                return dict(row, index=index, timing_branch_A=RUN_A, earlier_attempts=failures)
            except AssertionError as exc:
                if "Timestep too small" not in str(exc):
                    raise
                failures.append(f"{precision} integration stopped early")
    raise RuntimeError((index, method, failures))


def main():
    previous = RESULTS / "return-raw-clock.json"
    old = json.loads(previous.read_text())
    baseline = old["rows"]["playing"]
    rows = [None] * len(baseline)
    with ProcessPoolExecutor(max_workers=5, max_tasks_per_child=1) as pool:
        futures = {pool.submit(run_case, index, "gear"): index for index in range(len(rows))}
        for count, future in enumerate(as_completed(futures), 1):
            i = futures[future]
            row = future.result()
            base = baseline[i]
            assert abs(row["load_A"]["IP"] - base["load_A"]["IP"] - (RUN_A - .002)) < 1e-6
            assert abs(row["load_A"]["IN"] - base["load_A"]["IN"]) < 1e-6
            assert row["held_A"] == base["held_A"] and row["deck_sha256"] != base["deck_sha256"]
            rows[i] = row
            if count % 18 == 0:
                print(f"{count}/{len(rows)} playing cases", flush=True)
        extremes = {min(range(len(rows)), key=lambda i: rows[i][k]) for k in ("U4_min_V", "U5_min_V")}
        extremes.add(max(range(len(rows)), key=lambda i: max(rows[i]["junction_C"].values())))
        comparisons = []
        for i, future in [(i, pool.submit(run_case, i, "trap_half")) for i in sorted(extremes)]:
            cross = future.result()
            assert rows[i]["checks"] == cross["checks"]
            assert max(abs(rows[i][k] - cross[k]) for k in ("U4_min_V", "U5_min_V")) < .005
            assert max(abs(v - cross["junction_C"][k]) for k, v in rows[i]["junction_C"].items()) < .01
            comparisons.append(cross)
    # The fitted 5.1 kΩ input feed still bounds an empty branch. CB-432
    # imposed the per-case ceiling continuously, including both converters.
    empty = old["rows"]["empty"]
    for row in empty:
        assert row["timer_raw_A"] >= RUN_A
        assert abs(row["timer_raw_A"] - row["raw_ceiling_V"]/(5100*.99)) < 1e-12
    out = dict(checkpoint="CB-434", hardware_verified=False, run_A=RUN_A,
               input_floor_V=16-RUN_A*5100*1.01, supply=summarize(rows), rows=rows,
               comparisons=comparisons, reused_empty=dict(source=previous.name, rows=len(empty),
                    passed=sum(r["passed"] for r in empty), minimum_imposed_A=min(r["timer_raw_A"] for r in empty)),
               sources_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                               (previous, Path(__file__), Path(charger.__file__))},
               scope="Steady rectifier load with two 120 mW gate branches and 10 mA backed charger. Cold charging envelope inherited through the same timing feed resistor. No physical LDO startup, wiring or thermal measurement.")
    (RESULTS/"return-wire-feed.json").write_text(json.dumps(out, indent=2, allow_nan=False)+"\n")
    print(out["supply"], flush=True)


if __name__=="__main__":
    main()
