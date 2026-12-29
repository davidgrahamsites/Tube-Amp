"""Appendix to CB-442: measure the loaded return at exact frequencies and resolve its first treble crossing."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_loaded_return_mix import change, netlist
from check_return_bridge_waveform import SIM, sp
from check_return_equalizer_trim import assemble
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import apply_parts, model_paths

READOUT = (5000, 10000, 12000, 15000, 16000, 20000)
SPANS = ((499, 20, 5000), (1001, 5000, 15000), (5001, 15000, 20000))


def simulate(job):
    deck, sweeps = job
    sp.load(deck)
    try:
        sp.cmd("op")
        sp.cmd("save v(fx_return) v(tip)")
        response = {}
        for count, start, stop in sweeps:
            sp.cmd(f"ac lin {count} {start:.12f} {stop:.12f}")
            frequencies = np.real(sp.vector("frequency"))
            assert len(frequencies) == count
            assert max(abs(frequencies - np.linspace(start, stop, count))) < 1e-6
            transfer = np.array(sp.vector("v(fx_return)")) / sp.vector("v(tip)")
            assert np.isfinite(transfer).all()
            response.update(zip(np.round(frequencies, 8), transfer))
        return response
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def differences(d, ref):
    return np.array([20 * np.log10(abs(d[f] / ref[f])) for f in sorted(d)])


def first_cross(frequencies, errors, limit):
    for idx in np.flatnonzero((errors[:-1] <= limit) & (errors[1:] > limit)):
        return [float(frequencies[idx]), float(frequencies[idx + 1])]
    return None


def main(files):
    retained_file = SIM / "return-filter-redesign.json"
    native_file = SIM / "return-fixed-equalizer.json"
    retained = json.loads(retained_file.read_bytes())
    native_hash = json.loads(native_file.read_bytes())["native_deck_sha256"]["active"]
    models = model_paths(files)
    native = netlist(models.sic, models.diode, 6600, 42.26, 0, 0, "active", 1000)
    native = change(native, "RBLEED port 0 1meg", "RBLEED port 0 680k")
    assert sha256(native.encode()).hexdigest() == native_hash
    base = assemble(models, 91)
    assert fixture_hash(base) == retained["reference_deck_sha256"]
    labels, decks, old = [], [], []
    for assembly in retained["rows"]:
        for label, case in assembly["direct_loaded_AC"].items():
            circuit = apply_parts(base, case["parts"])
            assert fixture_hash(circuit) == case["deck_sha256"]
            labels.append((assembly["room_pattern"], label))
            decks.append(circuit)
            old.append(dict(zip(case["frequency_Hz"], case["error_dB"])))
    limit = retained["magnitude_limit_dB"]
    with ProcessPoolExecutor(max_workers=3) as pool:
        ref, *trials = pool.map(simulate, [(deck, SPANS) for deck in [native, *decks]])
        freq = np.array(sorted(ref))
        rows, zooms = [], []
        for i, signal in enumerate(trials):
            errors = differences(signal, ref)
            cross = first_cross(freq, errors, limit)
            overlap = sorted(set(old[i]) & set(signal))
            mismatch = max(abs(old[i][hz] - 20*np.log10(abs(signal[hz]/ref[hz]))) for hz in overlap)
            assert len(overlap) >= 6 and mismatch < 1e-6, (labels[i], mismatch)
            rows.append(dict(room_pattern=labels[i][0], condition=labels[i][1], fitted_deck_sha256=fixture_hash(decks[i]),
                             min_sampled_dB=float(min(errors)), max_sampled_dB=float(max(errors)),
                             earlier_ref_points=len(overlap), largest_replay_diff_dB=float(mismatch),
                             signed_error_dB={str(hz): float(20*np.log10(abs(signal[hz]/ref[hz]))) for hz in READOUT},
                             first_positive_crossing_Hz=None, dense_bracket_Hz=cross))
            if cross:
                zooms.append((i, (51, *cross)))
        fine_native = simulate((native, [sweep for _, sweep in zooms]))
        for (i, sweep), signal in zip(zooms, pool.map(simulate, [(decks[i], [s]) for i, s in zooms])):
            hz = np.array(sorted(signal))
            error = differences(signal, fine_native)
            bracket = first_cross(hz, error, limit)
            assert bracket and bracket[1] - bracket[0] <= .021
            low, high = np.searchsorted(hz, bracket)
            root = float(np.interp(limit, error[[low, high]], hz[[low, high]]))
            rows[i].update(first_positive_crossing_Hz=root, refined_bracket_Hz=bracket,
                           bracket_error_dB=[float(error[low]), float(error[high])])
        singles = [(i, (1, rows[i]["first_positive_crossing_Hz"], rows[i]["first_positive_crossing_Hz"])) for i, _ in zooms]
        direct_ref = simulate((native, [s for _, s in singles]))
        for (i, s), calculated in zip(singles, pool.map(simulate, [(decks[i], [s]) for i, s in singles])):
            residual = float(differences(calculated, direct_ref)[0] - limit)
            assert abs(residual) < 2e-7
            rows[i]["direct_single_tone_residual_dB"] = residual
    for row in rows:
        row["remaining_margin_to_limit_dB"] = {f: limit - abs(x) for f, x in row["signed_error_dB"].items()}
    bands = {}
    for key in map(str, READOUT):
        values = [r["signed_error_dB"][key] for r in rows]
        bands[key] = dict(range_dB=[min(values), max(values)], within=sum(abs(x)<=limit for x in values),
                          worst_margin_dB=limit-max(map(abs,values)))
    sources = [retained_file, native_file, Path(__file__), SIM.parent/"tools"/"check_return_filter_redesign.py",
               SIM.parent/"tools"/"check_return_equalizer.py", SIM.parent/"tools"/"check_return_equalizer_trim.py"]
    result = dict(checkpoint="CB-442 appendix", hardware_verified=False, magnitude_limit_dB=limit, test_frequencies_Hz=READOUT,
                  sweeps_count_start_end_Hz=SPANS, native_deck_sha256=native_hash, bands=bands, rows=rows,
                  source_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in sources},
                  scope="Signed small-signal gain difference, 20 log10 of the candidate JR1/J4 ratio relative to the native JR1/J4 ratio. Direct SPICE for all twelve retained spring-active CB-442 configurations and the native control. Grid spacing is 10 Hz up to 15 kHz and 1 Hz from 15 to 20 kHz. Crossing brackets use 51 direct points over 1 Hz, followed by a separate single-frequency solve at the interpolated crossing. No claim about sensitivity to untested component states or audibility. The full 20 Hz–20 kHz project band is retained.")
    target = SIM/"return-upper-band.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    tmp.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=3)
    main(parser.parse_args().models)
