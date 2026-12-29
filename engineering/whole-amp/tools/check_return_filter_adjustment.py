"""Check one adjustable feedback capacitor against common resistor and capacitor drift."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from return_filter_ports import capture, changed_command, ports, TONES
from screen_return_filter_parts import (
    PART, SIM, TRIM_NAME, apply_parts, assemble, model_paths, nominal_parts,
)


def main(files):
    screen_file = SIM / "return-filter-parts.json"
    screen = json.loads(screen_file.read_text())
    deck = assemble(model_paths(files), 91)
    base = nominal_parts(deck, (91, 0))
    branches = {}
    for match in PART.finditer(deck):
        branches.setdefault(tuple(match["nodes"].split()), []).append(match["name"])
    groups = list(branches.values())
    assert groups == screen["effective_branch_groups"]
    is_cap = np.array([group[0][0] == "C" for group in groups])

    def pack(parts):
        return np.array([sum(parts[name] for name in group) for group in groups])

    anchor = pack(base)
    z, out, ref, cmd = ports(deck, list(branches))

    def transfer(k, values):
        return changed_command(z[k], out[k], ref[k], cmd[k], anchor, values, is_cap, TONES[k])

    controls = []
    for name, new_value in [(TRIM_NAME, 82), ("Req2_r2", 154.154), ("Req1_rt", 23223.2)]:
        values = dict(base, **{name: new_value})
        predicted = np.array([transfer(k, pack(values)) for k in range(3)])
        direct = capture(apply_parts(deck, values), ["signal"])[:, 0]
        error = float(np.max(abs(predicted - direct)))
        if error > 1e-6:
            raise ValueError((name, error))
        controls.append(dict(component=name, substituted_value=new_value, max_complex_command_error_V=error))

    estimate = np.array(screen["reference_JR1_Vpk"])
    limits = np.array([screen["target_Vpk"][str(f)] for f in TONES])
    trim_index = groups.index([TRIM_NAME])
    sweep = np.arange(470, 1501) / 10
    results = []
    for grade in ("precision", "measured"):
        # Apply initial errors only. Use the two component sign patterns that
        # gave the lowest/highest 20 kHz command in the original 91 pF screen.
        parent = next(r for r in screen["rows"] if r["cap_pF"] == [91, 0] and r["grade"] == grade)
        errors = np.where(is_cap, .01 if grade == "precision" else .001, .001)
        for side in ("low", "high"):
            index = parent[side + "_indices"][2]
            signs = 2 * ((index >> np.arange(len(groups))) & 1) - 1
            fitted = np.tile(anchor * (1 + signs * errors), (len(sweep), 1))
            fitted[:, trim_index] = sweep
            conditions = [(0, 0), (-25, -30), (-25, 30), (25, -30), (25, 30)]
            margins = []
            for r_ppm, c_ppm in conditions:
                drift = 60e-6 * np.where(is_cap, c_ppm, r_ppm)
                installed = fitted * (1 + drift)
                ratios = np.stack([abs(transfer(k, installed) / cmd[k]) for k in range(3)], axis=-1)
                low = ratios * estimate[:, 0] - limits[:, 0]
                high = limits[:, 1] - ratios * estimate[:, 1]
                margins.append(np.minimum(low, high).min(axis=1))
            both = np.min(margins, axis=0)
            best_room = int(np.argmax(margins[0]))
            best_all = int(np.argmax(both))
            feasible = sweep[both >= 0]
            results.append(dict(initial_grade=grade, fitted_pattern=side, sign_index=index,
                                room_trim_pF=float(sweep[best_room]), room_margin_V=float(margins[0][best_room]),
                                room_trim_worst_drift_margin_V=float(both[best_room]),
                                best_all_trim_pF=float(sweep[best_all]), best_all_margin_V=float(both[best_all]),
                                passing_grid_points=int(len(feasible)), passing_trim_pF=feasible.tolist()))

    # A catalog temperature coefficient bounds each part independently unless
    # the supplier also guarantees tracking. Test the fitted, individually
    # trimmed assemblies again under the independent endpoint assumption.
    direction = 2 * ((np.arange(2 ** len(groups))[:, None] >> np.arange(len(groups))) & 1) - 1
    thermal = 60e-6 * np.where(is_cap, 30, 25)
    for result in results:
        initial = np.where(is_cap, .01 if result["initial_grade"] == "precision" else .001, .001)
        signs = 2 * ((result["sign_index"] >> np.arange(len(groups))) & 1) - 1
        fitted = anchor * (1 + signs * initial)
        fitted[trim_index] = result["best_all_trim_pF"]
        independent = []
        for k, hz in enumerate(TONES):
            lo, hi = np.inf, -np.inf
            for start in range(0, len(direction), 512):
                values = fitted * (1 + direction[start:start+512] * thermal)
                ratio = abs(transfer(k, values) / cmd[k])
                lo = min(lo, min(ratio) * estimate[k, 0])
                hi = max(hi, max(ratio) * estimate[k, 1])
            independent.append(dict(Hz=hz, low_Vpk=float(lo), high_Vpk=float(hi),
                                    margin_V=float(min(lo-limits[k, 0], limits[k, 1]-hi))))
        result["independent_drift_at_common_trim"] = independent
    k = TONES.index(20000)
    sensitivities = []
    for i, group in enumerate(groups):
        varied = anchor.copy()
        varied[i] *= 1.001
        delta = float((abs(transfer(k, varied) / cmd[k]) - 1) * estimate[k, 0])
        sensitivities.append(dict(branch=group, incremental_weak_JR1_V=delta))
    output = dict(checkpoint="CB-441", controls=controls, adjustment=results,
                  sensitivity_at_plus_0p1_percent=sorted(sensitivities, key=lambda v: -abs(v["incremental_weak_JR1_V"])),
                  hardware_verified=False, trim_grid_pF=[47, 150, .1],
                  scope="Small-signal estimates scaled to the saved large-signal nominal runs. Four specific initially fitted assemblies. Sweep one exact effective capacitor before drift, including the limits of both guard states. Apply one common resistor and one common capacitor coefficient at 60 K in the four sign combinations. Amplifiers held at their reference bias/temperature. The chosen common-coefficient trim is separately screened at all 65,536 signed coefficient endpoints of the 16 effective branches. Winding variation and interior extrema remain outside this check.",
                  source_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in
                                 (screen_file, Path(__file__), Path(__file__).with_name("return_filter_ports.py"))})
    (SIM / "return-filter-adjustment.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=3)
    main(parser.parse_args().models)
