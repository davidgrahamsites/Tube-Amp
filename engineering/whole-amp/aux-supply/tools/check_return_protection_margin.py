"""Check the U5 feed change and U4 sink target against the same CB-402 loads."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from hashlib import sha256
import json
from unittest.mock import patch

from check_return_mode_feed import trial_manifest
from check_return_protection_feed import CONTROL_A, GATE_SOURCE_W, RESULTS, run_trial, summarize
import reservoir_delivery

U5_FEED_OHM = 18.2
U4_SINK_K_W = 1.65


def revised(case, audio_A, gate_W, method="trap", *, held_A=CONTROL_A, raw_positive_A=0.):
    (route, job, baseline, wiring, old_A), original_method = case
    scenario = ((route, job, baseline, dict(wiring, sink_K_W=U4_SINK_K_W), old_A), original_method)
    compare = partial(reservoir_delivery.compare, u5_feed_ohm=U5_FEED_OHM)
    with patch.object(reservoir_delivery, "compare", compare):
        return run_trial(scenario, audio_A, held_A, gate_W, method, raw_positive_A=raw_positive_A)


def verified_trial(case, audio_A, gate_W, method):
    try:
        return revised(case, audio_A, gate_W, method)
    except AssertionError as exc:
        if "Timestep too small" not in str(exc):
            raise
        retry = "gear" if method == "trap" else "trap_half"
        row = revised(case, audio_A, gate_W, retry)
        row["numerical_retry"] = dict(original=method, reason="Incomplete transient, timestep too small")
        return row


def main():
    reference = RESULTS / "return-protection-feed.json"
    previous = json.loads(reference.read_text())
    cases = trial_manifest()[3]["mode_load"]
    audio = previous["audio_A"]
    groups = {name:[None] * len(cases) for name in ("allocated", "zero_gate_input")}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for group, watts in (("allocated", GATE_SOURCE_W), ("zero_gate_input", 0.)):
            futures = {pool.submit(verified_trial,c,audio,watts,"trap"):i for i,c in enumerate(cases)}
            for n, f in enumerate(as_completed(futures),start=1):
                i = futures[f]
                row = f.result()
                if group == "allocated":
                    old = previous["rows"][i]
                    assert row["deck_sha256"] == old["deck_sha256"]
                    assert abs(row["U4_min_V"] - old["U4_min_V"]) < 1e-6
                    expected = 11.4 - (11.4-old["U5_min_V"])*U5_FEED_OHM/19.1
                    assert abs(row["U5_min_V"] - expected) < 1e-6
                groups[group][i] = row
                if n % 18 == 0:
                    passed = sum(r["passed"] for r in groups[group] if r)
                    print(f"{group}: {n}/{len(cases)} checked, {passed} passed", flush=True)
        checks = []
        for group, rows in groups.items():
            limiting = sorted({min(range(len(rows)),key=lambda i:rows[i]["U4_min_V"]),
                               max(range(len(rows)),key=lambda i:max(rows[i]["junction_C"].values()))})
            futures = [(i,pool.submit(verified_trial,cases[i],audio,rows[i]["gate_input_W_each"],
                                          "trap_half" if rows[i]["integration"] == "gear" else "gear")) for i in limiting]
            for i,f in futures:
                row = f.result()
                base = rows[i]
                assert row["integration"] != base["integration"]
                assert row["checks"] == base["checks"] and abs(row["U4_min_V"]-base["U4_min_V"]) < .005
                assert all(abs(t-base["junction_C"][k]) < .01 for k,t in row["junction_C"].items())
                checks.append(dict(group=group,index=i,result=row))
    out = dict(checkpoint="CB-403", hardware_verified=False, source_sha256=sha256(reference.read_bytes()).hexdigest(),
               U5_feed_ohm=U5_FEED_OHM, U4_dedicated_sink_K_W=U4_SINK_K_W, shared_sink_K_W=2.90,
               ambient_C=70, raw_gate_power_trials_W_each=[0., GATE_SOURCE_W],
               scope="Both raw branches at the same endpoint. The held 5 V and audio supplies stay loaded. Electrical decks in allocated group match CB-402. Thermal and regulator input estimates only; no asymmetric gate loss or dynamic hold-up model.",
               summaries={k:summarize(v) for k,v in groups.items()},groups=groups,gear_checks=checks)
    (RESULTS/"return-protection-margin.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(json.dumps(out["summaries"]),flush=True)


if __name__ == "__main__":
    main()
