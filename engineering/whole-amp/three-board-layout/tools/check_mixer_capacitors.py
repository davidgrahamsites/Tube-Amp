"""Screen two mica capacitor grades against the loaded PA, receiver and mute fixtures."""

import argparse
from hashlib import sha256
from itertools import product
import json
import math
from multiprocessing import get_context
from pathlib import Path
import sys
from unittest.mock import patch

import check_pa_input_clamps as pa

MODULE = Path(__file__).resolve().parents[1]
RECEIVER = MODULE.parent / "effects-loop/common-buffer"
sys.path.insert(0, str(RECEIVER / "tools"))
from centered_gain import band, job
from centered_tones import tone
from receiver_tolerances import component, gain
from winding_witness import pulse, event, LIMITS, cases


def endpoint(p, tol, sign, temp):
    drift = (p * 0.0005 + 0.1) * sign
    slope = 70e-6 if sign * (temp - 25) > 0 else 0
    return p * (1 + sign * tol) * (1 + slope * (temp - 25)) + drift


def fault_case(arg):
    spec, sign, tol = arg
    temp = spec[3]
    local = endpoint(120, tol, sign, temp)
    terminal = endpoint(680, 0.01, sign, temp)
    # filter_faults.trial applies its historical 1.3% spread to each nominal. Pass
    # a compensated nominal to reproduce the intended actual value at CLOCAL8.
    vals = (470, 82, local / (1 + sign * 0.013), 38200)
    adjusted = (*spec[:4], terminal, *spec[5:])
    pair = ("395", "825")
    r = LIMITS[0]
    row = (
        event((((20, 20), adjusted), pair, vals, sign, r))
        if spec[2] == "charged"
        else pulse(((20, 20), adjusted, pair, vals, r, sign))
    )
    return dict(row, actual_local_pF=local, actual_terminal_pF=terminal, local_tolerance=tol)


def audio_case(args):
    models, frequency, sign, local_pct, cap_sign = args
    original = pa.build

    def with_mica(job):
        deck = original(job)
        for ref, pf, tolerance in [("CLOCAL8", 120, local_pct), ("Cterminal18", 680, 0.01)]:
            # CDE F characteristic 0..70 ppm/K, and separate long-term drift magnitude.
            value = endpoint(pf, tolerance, cap_sign, 85)
            old = f"{ref} FX_RETURN 0 {pf}p"
            deck = pa.replace_line(deck, old, f"{ref} FX_RETURN 0 {value}p")
        return deck

    with patch.object(pa, "build", with_mica):
        row = pa.measure(
            (*models, True, 2, "both", 300, frequency), capacitor=(10, sign, 19.8, 267, 0.02515)
        )
    row.update(local_part_tol=local_pct, cap_corner=cap_sign)
    return row


def replay(args, *, tone_bank_voltages=(2.16, 2.16)):
    models, row, local_tol, kind = args
    temp = row["temp_C"]
    if kind == "band":
        signs = row["C"][2:]
        fixture = job(
            models,
            row["harness_pF"],
            row["contact_pF"],
            temp == 85,
            row["L"],
            row["C"],
            row["divider"],
            row["RISO_ohm"],
            row["isolation_pF"],
        )
    else:
        s = row["cap_corner_sign"]
        signs = (s, s)
        spec = (
            *models,
            "audio",
            None,
            680 * (1 + 0.013 * s),
            4559,
            ("tone", row["target_Vpk"], temp == 85, *tone_bank_voltages, None, 0, False),
        )
        fixture = (
            ((row["charger_pair_pF"], spec), ("395", "825"), (470, 82, 120, 38200), s, row["RISO_ohm"]),
            row["harness_pF"],
            row["contact_pF"],
        )
    # A control run retains the original parts; otherwise overwrite final deck elements.
    original = gain._load

    def load(deck):
        if local_tol:
            for ref, pf, tol, s in zip(
                ("CLOCAL8", "Cterminal18"), (120, 680), (local_tol, 0.01), signs
            ):
                deck = component(deck, ref, f"{endpoint(pf, tol, s, temp)}p")
        original(deck)

    with patch.object(gain, "_load", load):
        result = band(fixture) if kind == "band" else tone(fixture)
    return dict(result, local_tolerance=local_tol, kind_of_test=kind)


def jobs(models):
    path = RECEIVER / "results"
    j = json.loads((path / "centered-gain.json").read_text())
    all_rows = j["corners"] + j["interior"] + j["peak"]
    tones = json.loads((path / "centered-tones.json").read_text())["rows"]
    for kind, rows in [("band", all_rows), ("tone", tones)]:
        selected = {}
        for t in (25, 85):
            group = [r for r in rows if r["temp_C"] == t]
            for key, reverse in (
                [("low_dB", False), ("high_dB", True)]
                if kind == "band"
                else [("gain_dB", False), ("gain_dB", True), ("thd_pct", True)]
            ):
                for r in sorted(group, key=lambda z: z[key], reverse=reverse)[:3]:
                    selected[json.dumps(r, sort_keys=True)] = r
        for r, tol in product(selected.values(), (0, 0.01, 0.05)):
            yield models, r, tol, kind


def score(pa_rows, faults, receiver):
    assert len(pa_rows) == 16 and all(r["complete"] for r in pa_rows)
    assert len(faults) == 96 and all(r["completed"] for r in faults)
    assert all(r.get("completed", True) for r in receiver)
    summary = {}
    for tol in (0.01, 0.05):
        audio = [r for r in pa_rows if r["local_part_tol"] == tol]
        fault = [r for r in faults if r["local_tolerance"] == tol]
        playing = [r["mixer_residual_V"] for r in fault if r["fixture"] == "finite"]
        quiet = [r["quiet_peak_V"] for r in fault if r["fixture"] == "charged"]
        ac = [r for r in receiver if r["local_tolerance"] == tol and r["kind_of_test"] == "band"]
        tones = [r for r in receiver if r["local_tolerance"] == tol and r["kind_of_test"] == "tone"]
        assert len(audio) == 8 and len(playing) == 16 and len(quiet) == 32 and ac and tones
        downstream = [20 * math.log10(r["receiver"]["fundamental_Vpk"] / 135) for r in audio]
        summary[str(tol)] = dict(
            hot_PA_gain_range_dB=[
                min(r["gain_error_dB"] for r in audio),
                max(r["gain_error_dB"] for r in audio),
            ],
            hot_FX_RETURN_gain_relative_to_135V_dB=[min(downstream), max(downstream)],
            hot_FX_RETURN_thd_pct_max=max(r["receiver"]["thd_pct"] for r in audio),
            pa_audio_pass=all(r["audio_pass"] for r in audio),
            max_pa_thd_pct=max(r["PA"]["thd_pct"] for r in audio),
            max_playing_fault_V=max(playing),
            max_quiet_fault_V=max(quiet),
            fault_pass=max(playing) <= 1 and max(quiet) <= 0.7,
            ac_cases=len(ac),
            min_ac_dB=min(r["low_dB"] for r in ac),
            max_ac_dB=max(r["high_dB"] for r in ac),
            tone_cases=len(tones),
            min_tone_dB=min(r["gain_dB"] for r in tones),
            max_tone_dB=max(r["gain_dB"] for r in tones),
            max_mixer_thd_pct=max(r["thd_pct"] for r in tones),
            receiver_pass=all(r["low_dB"] >= -0.5 and r["high_dB"] <= 0.5 for r in ac)
            and all(abs(r["gain_dB"]) <= 0.5 and r["thd_pct"] < 1 for r in tones),
        )
    return summary


def result(models, pa_rows, faults, receiver):
    references = list(jobs(models[:2]))
    assert len(references) == len(receiver)
    residuals = []
    for (_, reference, tolerance, kind), row in zip(references, receiver):
        assert tolerance == row["local_tolerance"] and kind == row["kind_of_test"]
        if tolerance == 0:
            metrics = ("low_dB", "high_dB") if kind == "band" else ("gain_dB", "thd_pct")
            residuals.extend(abs(reference[key] - row[key]) for key in metrics)
    assert max(residuals) < 0.001, max(residuals)
    hashes = [sha256(Path(path).read_bytes()).hexdigest() for path in models]
    assert hashes == [pa.pedal.MODEL_SHA, pa.pedal.DIODE_SHA, pa.BAV199_SHA]
    return dict(
        checkpoint="CB-164",
        models_sha256=dict(zip(("SiC", "US1G", "BAV199"), hashes)),
        original_fixture_max_replay_difference_dB_or_pct=max(residuals),
        limits=dict(gain_abs_dB=0.5, thd_pct=1, playing_V=1, charged_V=0.7),
        summary=score(pa_rows, faults, receiver),
        hot_pa=pa_rows,
        prescribed_source_faults=sorted(faults, key=lambda row: json.dumps(row, sort_keys=True)),
        receiver_selected_extremes=receiver,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "models", nargs=3, metavar="MODEL", help="SiC, US1G and BAV199 file paths, in order"
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--output", type=Path, default=MODULE / "review/mixer-capacitor-trials.json")
    args = parser.parse_args()
    model_pair = args.models[:2]
    pa_jobs = product([args.models], (20, 20000), (-1, 1), (0.01, 0.05), (-1, 1))
    fault_jobs = [
        (spec, sign, tol)
        for barriers, spec in cases(*model_pair)
        if barriers == (20, 20) and spec[2] in ("charged", "finite")
        for sign, tol in product((-1, 1), (0.01, 0.05))
    ]
    with get_context("spawn").Pool(args.workers, maxtasksperchild=4) as pool:
        pa_rows = pool.map(audio_case, pa_jobs, chunksize=1)
        faults = pool.map(fault_case, fault_jobs, chunksize=1)
        receiver = pool.map(replay, jobs(model_pair), chunksize=1)
    args.output.write_text(json.dumps(result(args.models, pa_rows, faults, receiver), indent=1) + "\n")
