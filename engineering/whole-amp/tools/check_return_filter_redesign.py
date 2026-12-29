"""CB-442. Test a calibrated low-drift return filter against both existing response requirements."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_return_bridge_waveform import SIM, measure
from check_return_equalizer import native_and_port
from check_return_equalizer_trim import assemble
from return_filter_ports import TONES, changed_command, ports
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import PART, TRIM_NAME, apply_parts, model_paths, nominal_parts

# Two adverse CB-441 precision patterns, plus all low and all high.
PATTERNS = (32077, 41650, 65535, 0)
GRADE_SOURCES = {
    "resistors": "https://www.vishay.com/docs/28779/tnpue3.pdf",
    "capacitors": "https://www.knowlescapacitors.com/getmedia/092ca658-af19-46bf-82db-149c2edc538a/KNO_MLCC_Catalog_1-24_R11_sm.pdf#page=75",
}


def loaded_band(deck, native):
    measured = measure(deck, ["v(signal)", "v(fx_return)", "v(tip)"])
    frequencies = sorted(hz for hz in measured if hz <= 20000)
    error = [20*np.log10(abs(measured[hz]["v(fx_return)"] / measured[hz]["v(tip)"] / native[hz]))
             for hz in frequencies]
    return dict(frequency_Hz=frequencies, error_dB=error,
                max_error_dB=max(error), min_error_dB=min(error),
                within_0p5_dB=max(abs(np.asarray(error))) <= .5,
                deck_sha256=fixture_hash(deck))


def main(files):
    models = model_paths(files)
    deck = assemble(models, 91)
    source_files = [SIM / name for name in ("return-filter-parts.json", "return-filter-adjustment.json",
                                            "transformer-return-window.json", "return-equalizer-trim.json",
                                            "return-pedal-pwm.json", "return-fixed-equalizer.json")]
    screen, previous, window, trim, *_ = [json.loads(p.read_bytes()) for p in source_files]
    prior_indices = {r["sign_index"] for r in previous["adjustment"] if r["initial_grade"] == "precision"}
    assert prior_indices == set(PATTERNS[:2])
    grouped = {}
    for match in PART.finditer(deck):
        grouped.setdefault(tuple(match["nodes"].split()), []).append(match["name"])
    groups = list(grouped.values())
    assert groups == screen["effective_branch_groups"]
    values = nominal_parts(deck, (91, 0))
    nominal = np.array([sum(values[n] for n in group) for group in groups])
    is_cap = np.array([group[0][0] == "C" for group in groups])
    trim_index = groups.index([TRIM_NAME])
    z, out, ref, cmd = ports(deck, list(grouped))
    def command_ratio(k, fitted):
        return abs(changed_command(z[k], out[k], ref[k], cmd[k], nominal, fitted, is_cap, TONES[k])/cmd[k])
    def unpack(fitted):
        return {n: values[n]*fitted[i]/nominal[i] for i, group in enumerate(groups) for n in group}
    anchors = np.array(screen["reference_JR1_Vpk"])
    limits = np.array([screen["target_Vpk"][str(hz)] for hz in TONES])
    native, _, _ = native_and_port(models, "active", window)
    control = loaded_band(deck, native)
    expected = trim["audio_band_difference_dB"]["91"]
    assert np.allclose([control["min_error_dB"], control["max_error_dB"]], expected, rtol=0, atol=1e-5)
    baseline_20 = control["error_dB"][-1]
    assert control["frequency_Hz"][-1] == 20000

    grid = np.arange(47, 150.01, .25)
    drift = 60e-6 * np.where(is_cap, 15, 5)
    all_signs = 2*((np.arange(2**len(groups))[:, None] >> np.arange(len(groups))) & 1)-1
    results = []
    for index in PATTERNS:
        initial = nominal*(1+all_signs[index]*np.where(is_cap, .01, .0002))
        options = np.tile(initial, (len(grid), 1))
        options[:, trim_index] = grid
        room = command_ratio(2, options)
        # Find the selected capacitance with the closest mid-window JR1 prediction.
        setting = int(np.argmin(abs(room - sum(limits[2])/sum(anchors[2]))))
        installed = options[setting]
        thermal_ranges = []
        endpoints_20 = []
        for k, hz in enumerate(TONES):
            ratios = []
            for start in range(0, len(all_signs), 512):
                parts = installed*(1+all_signs[start:start+512]*drift)
                ratios.extend(command_ratio(k, parts))
            indices = [int(np.argmin(ratios)), int(np.argmax(ratios))]
            bounds = np.asarray(ratios)[indices]*anchors[k]
            thermal_ranges.append(dict(Hz=hz, estimated_JR1_Vpk=bounds.tolist(), indices=indices,
                                       margin_V=min(bounds[0]-limits[k, 0], limits[k, 1]-bounds[1])))
            if hz == 20000:
                endpoints_20 = indices
        cases = {}
        for name, fitted in [("reference_temperature", installed),
                             ("low_20k_endpoint", installed*(1+all_signs[endpoints_20[0]]*drift)),
                             ("high_20k_endpoint", installed*(1+all_signs[endpoints_20[1]]*drift))]:
            parts = unpack(fitted)
            cases[name] = dict(parts=parts, **loaded_band(apply_parts(deck, parts), native))

        # Across the whole trim grid, check two physically valid, opposing
        # drift patterns. Passing these two conditions is necessary only.
        low_ratio = command_ratio(2, options*(1+all_signs[endpoints_20[0]]*drift))
        high_ratio = command_ratio(2, options*(1+all_signs[endpoints_20[1]]*drift))
        low_V = anchors[2, 0]*low_ratio
        upper_dB = baseline_20+20*np.log10(high_ratio)
        upper_equivalent_V = anchors[2, 0]*10**((.5-baseline_20)/20)
        balance = np.minimum(low_V-limits[2, 0], upper_equivalent_V-anchors[2, 0]*high_ratio)
        best = int(np.argmax(balance))
        results.append(dict(room_pattern=index, selected_pF=grid[setting], thermal_ranges=thermal_ranges,
                            direct_loaded_AC=cases,
                            joint_trim_grid=dict(best_pF=grid[best], low_weak_JR1_Vpk=low_V[best],
                                high_relative_to_native_dB=upper_dB[best], signed_equivalent_margin_V=balance[best],
                                number_passing=int(np.count_nonzero((low_V >= limits[2,0]) & (upper_dB <= .5))))))
        print(index, grid[setting], thermal_ranges[2], cases["high_20k_endpoint"]["max_error_dB"],
              results[-1]["joint_trim_grid"], flush=True)

    files_to_hash = [Path(__file__), *source_files, *[Path(__file__).with_name(name) for name in
                         ("return_filter_ports.py","check_return_equalizer.py","check_return_equalizer_trim.py")]]
    result = dict(checkpoint="CB-442", hardware_verified=False,
                  supplier_families=GRADE_SOURCES, source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files_to_hash},
                  reference_deck_sha256=fixture_hash(deck), signed_JR1_windows_Vpk=screen["target_Vpk"],
                  magnitude_limit_dB=.5, initial_resistor_fraction=.0002, initial_capacitor_fraction=.01,
                  resistor_ppm_per_K=5, capacitor_ppm_per_K=15, excursion_K=60,
                  independent_thermal_endpoint_count=len(all_signs), trim_grid_pF=[47,150,.25],
                  original_loaded_control=control, rows=results,
                  scope="Four assembled component patterns. The first feedback capacitor is fitted individually. "
                        "All high/low combinations of 16 effective thermal branches at each tone. JR1 fundamentals "
                        "are estimates scaled from earlier large-signal simulations. Loaded AC uses the full "
                        "nominal-winding, spring-active pedal-to-mixer circuit, including both op-amp vendor models. "
                        "The two-condition trim search scales the nominal 20 kHz native ratio by the calculated "
                        "change at the bridge command. No new large-signal or physical test. Supplier grades are "
                        "family-level references; exact parts, physical trim resolution and landed cost are open.")
    output = SIM / "return-filter-redesign.json"
    tmp = output.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, indent=1, allow_nan=False, default=lambda x:x.item())+"\n")
    tmp.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=3)
    main(parser.parse_args().models)
