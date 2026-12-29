"""Screen separate held logic and two floating mute supplies on the CB-395 feed."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from unittest.mock import patch

from check_return_mode_feed import trial_manifest
from check_return_driver_feed import FEED_LIMITS, RESULTS, describe_feed, simulate_supply
import screen_envelope

CONTROL_A = .007
GATE_SOURCE_W = .12  # Per raw branch, includes all preregulator and converter losses.
RAW_FLOORS_V = (16., 17.5)


def run_trial(case, audio_A, held_A, gate_W, method="trap", *, raw_positive_A=0.):
    (route, job, baseline, wiring, _), _ = case
    reservoir, selector, load, *rest = job
    pos, neg = (gate_W / floor for floor in RAW_FLOORS_V)
    pos += raw_positive_A
    new_reservoir = dict(reservoir, charger_input_A_each=reservoir["charger_input_A_each"] + pos,
                         negative_charger_A=reservoir["negative_charger_A"] + neg)
    new_load = dict(load, logic_5V_A=load["logic_5V_A"] + held_A)
    deck = screen_envelope.deck

    def integration(*args):
        text = deck(*args)
        assert text.count("method=trap") == 1
        if method == "trap":
            return text
        assert method in ("gear", "trap_half")
        if method == "gear":
            return text.replace("method=trap", "method=gear trtol=7")
        contract, scenario, step = args
        return deck(contract, scenario, step / 2).replace("method=trap", "method=trap trtol=7")

    with patch.object(screen_envelope, "deck", integration):
        native = simulate_supply((new_reservoir, selector, new_load, *rest), wiring,
                                 "positive_regulated", audio_A, FEED_LIMITS)
    for side, expected in (("IP", audio_A + held_A + pos), ("IN", neg)):
        assert abs(native["load_A"][side] - baseline["load_A"][side] - expected) < 1e-6
    assert native["kcl_error_A"] < 1e-5
    row = describe_feed(route, baseline, wiring, audio_A, native)
    feed = row["feeds"]["7.2"]
    feed["checks"]["U5_headroom"] = native["U5_input_min_V"] >= 8
    return dict(path=route, load=row["load_profile"], mains_V=row["mains_V"], selector_V=selector["selector_V"],
                curve=row["curve"], reservoir=reservoir["leakage_case"], integration=method,
                audio_A=audio_A, held_A=held_A, gate_input_W_each=gate_W, load_A=native["load_A"],
                base_sha256=row["base_sha256"], deck_sha256=row["deck_sha256"], KCL_residual_A=row["KCL_residual_A"],
                positive_range_V=row["positive_range_V"], negative_range_V=row["negative_magnitude_range_V"],
                winding_rms_A=row["winding_rms_A"], U4_min_V=feed["U4_min_V"], U5_min_V=native["U5_input_min_V"],
                junction_C=feed["junction_C"], checks=feed["checks"], passed=all(feed["checks"].values()))


def summarize(rows):
    return dict(cases=len(rows), passed=sum(r["passed"] for r in rows),
                raw_positive_min_V=min(r["positive_range_V"][0] for r in rows),
                raw_negative_min_V=min(r["negative_range_V"][0] for r in rows),
                raw_positive_max_V=max(r["positive_range_V"][1] for r in rows),
                raw_negative_max_V=max(r["negative_range_V"][1] for r in rows),
                U4_min_V=min(r["U4_min_V"] for r in rows), U5_min_V=min(r["U5_min_V"] for r in rows),
                hottest_C={ref:max(r["junction_C"][ref] for r in rows) for ref in rows[0]["junction_C"]},
                winding_max_rms_A=max(r["winding_rms_A"] for r in rows),
                failed_checks={key:sum(not r["checks"][key] for r in rows) for key in rows[0]["checks"]})


def main():
    files, _, old_indices, manifest = trial_manifest()
    cases = manifest["mode_load"]
    previous_file = RESULTS / "return-mode-feed.json"
    sensor_file = RESULTS.parents[1] / "simulation/return-detector-inputs.json"
    files += [previous_file, sensor_file]
    mode, old, sensor = (json.loads(p.read_text()) for p in (files[0], previous_file, sensor_file))
    divider_A = max(r["extra_bridge_rail_A"] for r in sensor["passive_loading"])
    audio_A = mode["all_20kHz_supply_trial_A"] - mode["protection_trial_A"] + divider_A
    rows = [None] * len(cases)
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = {pool.submit(run_trial, c, audio_A, CONTROL_A, GATE_SOURCE_W):i for i,c in enumerate(cases)}
        for n, future in enumerate(as_completed(jobs), start=1):
            rows[jobs[future]] = future.result()
            if n % 12 == 0:
                print(f"{n}/{len(rows)} verified", flush=True)
        limiting = sorted({min(range(len(rows)), key=lambda i:rows[i]["U4_min_V"]),
                           max(range(len(rows)), key=lambda i:max(rows[i]["junction_C"].values()))})
        controls = [pool.submit(run_trial, cases[i], mode["all_20kHz_supply_trial_A"], 0., 0.) for i in old_indices]
        checks = [pool.submit(run_trial, cases[i], audio_A, CONTROL_A, GATE_SOURCE_W, "gear") for i in limiting]
        adverse = [pool.submit(run_trial, cases[i], audio_A, CONTROL_A, watts)
                   for watts in (0., .6) for i in limiting]
        controls, checks, adverse = ([f.result() for f in group] for group in (controls, checks, adverse))
    for i, r in zip(old_indices, controls, strict=True):
        prior = old["rows"]["mode_load"][i]
        assert r["deck_sha256"] == prior["deck_sha256"]
        assert abs(r["U4_min_V"] - prior["feeds"]["7.2"]["U4_min_V"]) < 1e-6
        assert all(abs(t-prior["feeds"]["7.2"]["junction_C"][k])<1e-6 for k,t in r["junction_C"].items())
    for i, r in zip(limiting, checks, strict=True):
        assert abs(r["U4_min_V"] - rows[i]["U4_min_V"]) < .005 and r["checks"] == rows[i]["checks"]
        assert all(abs(t-rows[i]["junction_C"][k])<.01 for k,t in r["junction_C"].items())
    report = dict(checkpoint="CB-402", hardware_verified=False,
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
                  scope="Steady 20 kHz bridge budget and fixed input-current trial at rated rail floors. Both local converters are on. The 7 mA held supply is trial-fed through U4/U5. Raw branches each feed one separate gate converter in addition to earlier charger loads. Includes no enabled converter selection, hold-up or rail-sequencing proof.",
                  audio_A=audio_A, divider_A=divider_A, held_A=CONTROL_A, gate_input_W_each=GATE_SOURCE_W,
                  raw_floors_V=RAW_FLOORS_V, feed_ohm=7.2, shared_sink_K_W=2.90,
                  summary=summarize(rows), rows=rows, limiting_indices=limiting,
                  controls=controls, gear_checks=checks, gate_power_sensitivity=adverse)
    (RESULTS/"return-protection-feed.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(report["summary"]), flush=True)


if __name__ == "__main__":
    main()
