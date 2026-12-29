"""CB-446. Compare narrower musical passbands on the previously simulated CB-442 circuits."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_return_upper_band import assemble, apply_parts, change, fixture_hash, model_paths, netlist, SIM, simulate

BANDS = (5000, 8000, 10000, 15000, 16000, 20000)
# All points retain their old frequency coordinates. The fine 15–20 kHz minima,
# maxima and refined first crossings are imported from the existing CB-442 receipt.
SPANS = ((999, 20, 10000), (401, 10000, 20000))
CONDITION = {
    "reference_temperature": "At trim temperature",
    "low_20k_endpoint": "Lowest 20 kHz output",
    "high_20k_endpoint": "Highest 20 kHz output",
}
ASSEMBLY = {32077: "Mixed parts A", 41650: "Mixed parts B", 65535: "All high", 0: "All low"}


def extrema(frequencies, errors):
    amin, amax = int(np.argmin(errors)), int(np.argmax(errors))
    worst = amin if abs(errors[amin]) > abs(errors[amax]) else amax
    return dict(min_dB=float(errors[amin]), max_dB=float(errors[amax]), worst_signed_dB=float(errors[worst]),
                worst_frequency_on_grid_Hz=float(frequencies[worst]))


def main(files):
    retained_file = SIM/"return-filter-redesign.json"
    dense_file = SIM/"return-upper-band.json"
    strong_file = SIM/"return-filter-parts.json"
    retained, dense, strong = [json.loads(p.read_bytes()) for p in (retained_file, dense_file, strong_file)]
    models = model_paths(files)
    base = assemble(models, 91)
    assert fixture_hash(base) == retained["reference_deck_sha256"]
    control = netlist(models.sic, models.diode, 6600, 42.26, 0, 0, "active", 1000)
    control = change(control, "RBLEED port 0 1meg", "RBLEED port 0 680k")
    assert sha256(control.encode()).hexdigest() == dense["native_deck_sha256"]
    rows, jobs = [], [(control, SPANS)]
    for assembly in retained["rows"]:
        for condition, case in assembly["direct_loaded_AC"].items():
            pattern = assembly["room_pattern"]
            prior, = [r for r in dense["rows"] if r["room_pattern"] == pattern and r["condition"] == condition]
            circuit = apply_parts(base, case["parts"])
            assert fixture_hash(circuit) == case["deck_sha256"] == prior["fitted_deck_sha256"]
            rows.append(dict(assembly=ASSEMBLY[pattern], room_pattern=pattern, condition=condition,
                condition_label=CONDITION[condition], deck_sha256=case["deck_sha256"],
                first_crossing_Hz=prior["first_positive_crossing_Hz"], first_crossing_direction=(
                    "above +0.5 dB" if prior["first_positive_crossing_Hz"] is not None else None),
                validated_crossing_bracket_Hz=prior.get("refined_bracket_Hz"),
                full_band_dense_min_dB=prior["min_sampled_dB"], full_band_dense_max_dB=prior["max_sampled_dB"]))
            assert prior["min_sampled_dB"] > -.5
            jobs.append((circuit, SPANS))
    assert len(jobs) == 13
    with ProcessPoolExecutor(max_workers=3) as pool:
        reference, *responses = pool.map(simulate, jobs)
    grid = np.array(sorted(reference))
    graph_hz = np.array([f for f in grid if f % 100 == 0 or f == 20])
    for row, response, prior in zip(rows, responses, dense["rows"], strict=True):
        assert prior["fitted_deck_sha256"] == row["deck_sha256"]
        errors = np.array([20*np.log10(abs(response[h]/reference[h])) for h in grid])
        # Independent consistency check at each exact archived frequency.
        assert max(abs(errors[np.searchsorted(grid,int(h))]-v) for h,v in prior["signed_error_dB"].items()) < 1e-7
        row["point_error_dB"] = {str(h):float(errors[np.searchsorted(grid,h)]) for h in BANDS}
        row["passbands"] = {}
        for cutoff in BANDS:
            mask = grid<=cutoff
            values = extrema(grid[mask],errors[mask])
            if cutoff == 20000:
                values["min_dB"] = row["full_band_dense_min_dB"]
                values["max_dB"] = row["full_band_dense_max_dB"]
                values["worst_signed_dB"] = max((values["min_dB"],values["max_dB"]), key=abs)
            values["within_half_dB"] = abs(values["worst_signed_dB"])<=.5
            values["remaining_margin_dB"] = .5-abs(values["worst_signed_dB"])
            row["passbands"][str(cutoff)] = values
        row["graph_signed_error_dB"] = [round(float(errors[np.searchsorted(grid,f)]),7) for f in graph_hz]
    summary = {}
    for cutoff in BANDS:
        key = str(cutoff)
        winner = max(rows, key=lambda r:abs(r["passbands"][key]["worst_signed_dB"]))
        cases = [r["passbands"][key] for r in rows]
        summary[key] = dict(min_dB=min(c["min_dB"] for c in cases),max_dB=max(c["max_dB"] for c in cases),
            largest_signed_error_dB=winner["passbands"][key]["worst_signed_dB"],
            worst_assembly=winner["assembly"], worst_condition=winner["condition_label"],
            within_half_dB=sum(c["within_half_dB"] for c in cases), tested=len(cases))
    estimates = []
    for assembly in retained["rows"]:
        estimates.append(dict(assembly=ASSEMBLY[assembly["room_pattern"]],room_pattern=assembly["room_pattern"],
                              at_existing_strong_tones=assembly["thermal_ranges"]))
    sources = [retained_file,dense_file,strong_file,Path(__file__),Path(__file__).with_name("check_return_upper_band.py")]
    record = dict(checkpoint="CB-446", hardware_verified=False, native_deck_sha256=dense["native_deck_sha256"],
        definition="20 log10 of the loaded JR1/J4 voltage ratio with the candidate divided by the original ratio. "
                   "Positive values mean a rise relative to the original at that frequency. Each band begins at 20 Hz.",
        scope="Twelve previously verified spring-active, nominal-winding configurations, comprising four trimmed "
              "assemblies at three conditions. Existing small-signal circuits replayed at 10 Hz intervals below "
              "10 kHz and 25 Hz intervals above. The 20 kHz band's extrema and every first crossing use the "
              "earlier finer grid (1 Hz in the upper 5 kHz), with direct single-frequency confirmation of each crossing. "
              "Worst-frequency fields identify a point on the replay grid. No interpolation for cutoff values. "
              "The graph uses a 100 Hz subset.",
        large_signal_scope="Earlier estimates scale the measured-in-simulation JR1 fundamental at 20 Hz, 1 kHz "
                           "and 20 kHz. Each range covers 65,536 thermal endpoints of its trimmed assembly. "
                           "No direct full-level results at 5, 8 or 10 kHz are inferred. These electrical figures "
                           "do not establish loudspeaker response or physical winding behavior.",
        graph_frequency_Hz=graph_hz.tolist(), rows=rows, summary=summary,
        earlier_strong_tone_limits_Vpk=strong["target_Vpk"], earlier_strong_tone_estimates=estimates,
        source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources})
    target = SIM/"return-passband.json"
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    temp.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=3,metavar="MODEL")
    main(parser.parse_args().models)
