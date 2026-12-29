"""Replay the auxiliary supply at the mode-specific load of the effects return."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from math import ceil
from unittest.mock import patch

import screen_envelope

from check_return_driver_feed import RESISTANCES, RESULTS, evaluate, limiting_corners, rectifier_jobs


def run_case(args):
    case, method = args
    if method == "historical":
        row = evaluate(case)
    else:
        original = screen_envelope.deck

        def deck(*args):
            text = original(*args)
            assert text.count("method=trap") == 1
            return text.replace("method=trap", f"method={method} trtol=7")

        with patch.object(screen_envelope, "deck", deck):
            row = evaluate(case)
    row["integration"] = "trap" if method == "historical" else method
    return row


def summarize(rows):
    out = {}
    for ohms in RESISTANCES:
        feeds = [row["feeds"][str(ohms)] for row in rows]
        out[str(ohms)] = dict(
            passed=sum(f["all_pass"] for f in feeds), total=len(feeds),
            u4_min_V=min(f["U4_min_V"] for f in feeds),
            hottest_C={ref:max(f["junction_C"][ref] for f in feeds) for ref in ("U4", "U5", "U6", "U7")},
            failures={check:sum(not f["checks"][check] for f in feeds) for check in feeds[0]["checks"]},
        )
    return out


def trial_manifest():
    files = [RESULTS.parent.parent / "simulation" / "return-mode-current.json"] + [RESULTS / n for n in (
        "dual-cutoff-feed.json", "fused-bank-feed.json", "repacked-bank-copper.json", "return-driver-feed.json",
    )]
    mode, base, fused, mesh, prior = [json.loads(p.read_text()) for p in files]
    low = dict(limiting_corners(base, fused, mesh)[0][2], shared_sink_K_W=2.90)
    hot, = [s for s in fused["scenarios"] if s["name"] == "heat at improved sink"]
    lead = hot["external_ohm_per_branch"]
    heat = dict(lead=lead, delivery=(lead,)*3, arms=tuple(dict.fromkeys(group, 0.) for group in low["arms"]),
                common=(0., 0.), winding_C=hot["winding_C"], iq_A=hot["eFuse_iq_A"],
                series_ohm=hot["assumed_eFuse_on_ohm"], sink_K_W=hot["U4_sink_to_air_K_W"], shared_sink_K_W=2.90)
    jobs = rectifier_jobs()
    cases = [(name, job, source, wiring) for name, rows, wiring in (
        ("loaded wiring", base["rows"], low), ("least-loss heating", hot["rows"], heat))
        for job, source in zip(jobs, rows, strict=True)]
    assert len(cases) == 72
    historical = [r for r in prior["rows"] if r["extra_positive_A"]]
    assert len(historical) == len(cases)
    for case, old in zip(cases, historical, strict=True):
        assert (case[0], case[2]["deck_sha256"]) == (old["path"], old["base_sha256"])
    low_i = min(range(36), key=lambda i:historical[i]["feeds"]["7.2"]["U4_min_V"])
    heat_i = max(range(36, 72), key=lambda i:max(historical[i]["feeds"]["7.2"]["junction_C"].values()))
    controls = [historical[low_i], historical[heat_i]]
    limiting = [cases[low_i], cases[heat_i]]
    primary = mode["all_20kHz_supply_trial_A"]
    # Round upward to the next microampere for the separately identified loss test.
    loss = ceil(mode["loss_sensitivity_A"] * 1e6) / 1e6
    groups = {
        "controls": [((*case, prior["added_15V_A"]), "historical") for case in limiting],
        "mode_load": [((*case, primary), "historical") for case in cases],
        "added_loss": [((*case, loss), "trap") for case in limiting],
        "method_cross_checks": [((*case, primary), "gear") for case in limiting],
    }
    return files, controls, (low_i, heat_i), groups


def write_receipt(files, historical_controls, indices, manifest, results):
    for key, trials in manifest.items():
        for (case, method), row in zip(trials, results[key], strict=True):
            name, job, baseline, _, amps = case
            assert row["path"] == name and row["extra_positive_A"] == amps
            assert row["base_sha256"] == baseline["deck_sha256"]
            assert (row["mains_V"],row["load_profile"],row["curve"]) == (job[0]["mains_V"],job[2]["name"],job[3])
            row.update(reservoir_case=job[0]["leakage_case"], selector_V=job[1]["selector_V"],
                       integration="trap" if method == "historical" else method)
    for row, old in zip(results["controls"], historical_controls, strict=True):
        assert row["deck_sha256"] == old["deck_sha256"]
        for ohms in RESISTANCES:
            a, b = old["feeds"][str(ohms)], row["feeds"][str(ohms)]
            assert abs(a["U4_min_V"] - b["U4_min_V"]) < 1e-6
            assert all(b["junction_C"][ref] <= a["junction_C"][ref] + 1e-6 for ref in a["junction_C"])
    for i, cross in zip(indices, results["method_cross_checks"], strict=True):
        for ohms in RESISTANCES:
            a, b = (r["feeds"][str(ohms)] for r in (results["mode_load"][i],cross))
            assert abs(a["U4_min_V"] - b["U4_min_V"]) < .005
            assert max(abs(t - b["junction_C"][k]) for k,t in a["junction_C"].items()) < .01
    groups = {key:results[key] for key in ("mode_load","added_loss")}
    out = dict(checkpoint="CB-395", hardware_verified=False, shared_sink_K_W=2.90, primary_resistance_ohm=7.2,
               source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
               added_positive_A={key:rows[0]["extra_positive_A"] for key,rows in groups.items()},
               summaries={key:summarize(rows) for key, rows in groups.items()},
               controls=results["controls"], method_cross_checks=results["method_cross_checks"], rows=groups,
               scope="72 primary conditions, plus two historical limiting corners with 0.20 W extra loss rounded up to the next microampere. Two historical electrical replays and two independent Gear checks of the primary limiting cases. Positive-rail loading only.")
    path = RESULTS / "return-mode-feed.json"
    path.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    print(json.dumps(out["summaries"]), flush=True)


def main():
    files, controls, indices, manifest = trial_manifest()
    results = {key:[None] * len(tasks) for key,tasks in manifest.items()}
    with ProcessPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(run_case,pair):(key,i) for key,tasks in manifest.items() for i,pair in enumerate(tasks)}
        for future in as_completed(futures):
            key, i = futures[future]
            results[key][i] = future.result()
    write_receipt(files, controls, indices, manifest, results)


if __name__ == "__main__":
    main()
