"""Replay the two limiting CB-442 precision filter assemblies at full pedal level."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from tempfile import gettempdir

from check_return_filter_fitted import test
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import SIM, apply_parts, assemble, model_paths, nominal_parts

FREQUENCY = 20000


def test_case(args):
    testspec, cache, signature = args
    identities = json.dumps([signature, *testspec[1:]], sort_keys=True).encode()
    key = sha256(identities).hexdigest()
    saved = cache / (key + ".json")
    if saved.exists():
        return json.loads(saved.read_bytes())
    row = test(testspec)
    step = row.pop("step_ns")
    row["switched_max_step_ns"] = step
    row["averaged_max_step_ns"] = 1e9 / (FREQUENCY * (2400 if step == 5 else 1200))
    temporary = saved.with_suffix(".tmp")
    temporary.write_text(json.dumps(row, allow_nan=False))
    temporary.replace(saved)
    return row


def main(files, cache, workers):
    models = model_paths(files)
    base = assemble(models, 91)
    source = SIM / "return-filter-redesign.json"
    reference = SIM / "return-ready-capacitance.json"
    prior = SIM / "return-filter-fitted.json"
    selected = json.loads(source.read_bytes())
    assert fixture_hash(base) == selected["reference_deck_sha256"]
    lo, hi = selected["signed_JR1_windows_Vpk"][str(FREQUENCY)]
    assert [lo, hi] == json.loads(reference.read_bytes())["receiver_target_Vpk"]
    corners = {}
    jobs = []
    for side, index, rank in (("low", 0, min), ("high", 1, max)):
        def predicted(assembly):
            tone, = (row for row in assembly["thermal_ranges"] if row["Hz"] == FREQUENCY)
            return tone["estimated_JR1_Vpk"][index]
        build = rank(selected["rows"], key=predicted)
        fit = build["direct_loaded_AC"][side + "_20k_endpoint"]
        name = f"precision {side}"
        assert fixture_hash(apply_parts(base, fit["parts"])) == fit["deck_sha256"]
        corners[name] = dict(assembly_pattern=build["room_pattern"], selected_trim_pF=build["selected_pF"],
                             predicted_Vpk=predicted(build), fitted_AC_deck_sha256=fit["deck_sha256"],
                             part_values=fit["parts"], gate_bias_magnitude_V=15.75 if side=="low" else 18.55,
                             extra_leakage_ohm_per_JFET=675000 if side=="low" else None)
        for ns in (5, 10):
            for pf in (0, 3):
                jobs.append((models, name, fit["parts"], FREQUENCY, side, ns, pf))
    jobs.append((models, "CB-429 control", nominal_parts(base, (91, 0)), FREQUENCY, "low", 5, 3))
    inputs = [source, reference, prior, Path(__file__), *[Path(__file__).with_name(n) for n in (
        "check_return_filter_fitted.py", "check_return_pedal_pwm.py", "check_return_equalizer_trim.py",
        "check_return_equalizer.py", "screen_return_filter_parts.py", "return_pedal_reference.py")]]
    hashes = {file.name: sha256(file.read_bytes()).hexdigest() for file in inputs}
    signature = sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    cache.mkdir(parents=True, exist_ok=True)
    trials = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(test_case, (job, cache, signature)) for job in jobs]
        for future in as_completed(futures):
            row = future.result()
            actual = row["switched"]["fundamental_Vpk"]
            row.update(signed_voltage_margin_V=min(actual-lo, hi-actual), in_range=bool(lo <= actual <= hi))
            trials.append(row)
            print(row["assembly"], row["switched_max_step_ns"], row["added_pF"], actual, flush=True)
    trials.sort(key=lambda r: (r["assembly"], r["added_pF"], r["switched_max_step_ns"]))
    nominal, = (r for r in trials if r["assembly"] == "CB-429 control")
    reference_row, = (r for r in json.loads(reference.read_bytes())["rows"]
                      if r["added_pF_per_island"] == 3 and r["max_step_ns"] == 5)
    control, = (r for r in json.loads(prior.read_bytes())["rows"] if r["assembly"] == "CB-429 control")
    assert control["averaged_deck"] == nominal["averaged_deck"] and control["switched_deck"] == nominal["switched_deck"]
    control_error = abs(nominal["switched"]["fundamental_Vpk"] - reference_row["fundamental_Vpk"]["fx_return"])
    assert control_error < .001
    paired = []
    for name in corners:
        for pf in (0, 3):
            pair = [r for r in trials if r["assembly"] == name and r["added_pF"] == pf]
            assert {r["switched_max_step_ns"] for r in pair} == {5, 10}
            amplitudes = [r["switched"]["fundamental_Vpk"] for r in pair]
            paired.append(dict(assembly=name, added_pF=pf, paired_step_spread_V=max(amplitudes)-min(amplitudes)))
    result = dict(checkpoint="CB-442 full-level 20 kHz appendix", hardware_verified=False, source_sha256=hashes,
                  target_Vpk=[lo, hi], controls=dict(replay_CB429_difference_V=control_error),
                  selected_corners=corners, rows=trials, paired=paired,
                  scope="Pedal source 1.35 V peak through 100 ohms, 500 pF cable; 18 cycles, 400 kHz centered PWM. Each floating island has 6 pF before the stated 0 or 3 pF addition. Fundamental at JR1 is taken on the final cycle. Extremes were nominated from the four tested CB-442 fitted assemblies. The step difference is a convergence observation, not total uncertainty. Native 20 Hz–20 kHz small-signal and other T05 criteria remain in force.")
    output = SIM / "return-precision-playback.json"
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    temp.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=3)
    parser.add_argument("--cache", type=Path, default=Path(gettempdir())/"renegade-cb442-precision-playback")
    parser.add_argument("--workers", type=int, default=6)
    opts = parser.parse_args()
    main(opts.models, opts.cache, opts.workers)
