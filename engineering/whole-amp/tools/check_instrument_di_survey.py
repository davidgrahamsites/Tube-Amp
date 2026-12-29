#!/usr/bin/env python3
"""Measure selected IDMT guitar outputs. Supply the official ZIP or an extracted V2 directory.

python3 check_instrument_di_survey.py /path/to/IDMT-SMT-GUITAR_V2.zip
A partial extracted directory containing the 33 wave/annotation pairs also works.
No audio is copied into the project. Requires Python 3 and NumPy.
"""
import argparse
import hashlib
import io
import json
import wave
import zipfile
from collections import defaultdict
from contextlib import ExitStack
from pathlib import Path
from xml.etree import ElementTree

import numpy as np

ROOT = "IDMT-SMT-GUITAR_V2"
DESCRIPTION = "SMT_GUITAR_dataset_description.pdf"
SETTINGS = ("Fender Strat Clean Neck SC", "Ibanez Power Strat Clean Bridge HU",
            "Ibanez Power Strat Clean Neck HU", "Ibanez Power Strat Clean Bridge+Neck SC")
PITCH_CODES = {"40100", "45200", "50300", "55400", "59500", "64600", "76612"}
ACOUSTIC = {"classical_4_60BPM.wav", "folk_1_80BPM.wav"}
BAND_EDGES = [20, 80, 1000, 5000, 10000, 16000, 20000]
RATE = 44100
LENGTH = int(0.08 * RATE)
HANN = np.hanning(LENGTH)
FREQUENCIES = np.fft.rfftfreq(LENGTH, 1 / RATE)
MASKS = [(FREQUENCIES >= lo) & (FREQUENCIES < hi) for lo, hi in zip(BAND_EDGES, BAND_EDGES[1:])]
TECHNIQUES = {"FS": "fingerstyle", "PK": "picked", "MU": "muted"}


def selected(path):
    parts = Path(path).parts
    if "audio" not in parts or not path.endswith(".wav"):
        return False
    if parts[0] == "dataset1" and parts[1] in SETTINGS:
        return parts[-1].split("-")[1] in PITCH_CODES
    if parts[0] == "dataset2":
        return parts[-1] in {"FS_Lick1_FN.wav", "FS_Lick1_KN.wav", "FS_Lick1_MN.wav"}
    return parts[:3] == ("dataset4", "acoustic_pickup", "slow") and parts[-1] in ACOUSTIC


def read_pcm(blob):
    with wave.open(io.BytesIO(blob), "rb") as audio:
        bits = 8 * audio.getsampwidth()
        if (audio.getframerate(), audio.getnchannels()) != (RATE, 1) or bits not in (16, 24):
            raise ValueError("Unexpected source WAV format")
        raw = audio.readframes(audio.getnframes())
    if bits == 16:
        return np.frombuffer(raw, "<i2").astype(float) / 32768, bits
    xyz = np.frombuffer(raw, "u1").reshape(-1, 3).astype(np.int32)
    packed = xyz[:, 0] | (xyz[:, 1] << 8) | (xyz[:, 2] << 16)
    signed = (packed ^ 0x800000) - 0x800000
    return signed.astype(float) / 8388608, bits


def rms(x):
    return float(np.sqrt(np.mean(x * x)))


def band_powers(x):
    """One-sided, window-corrected mean square for each band in digital full-scale units."""
    if len(x) != LENGTH:
        raise ValueError("Expected one 80 ms window")
    spectrum = abs(np.fft.rfft((x - np.mean(x)) * HANN)) ** 2
    spectrum *= 2 / (LENGTH * np.dot(HANN, HANN))
    return np.array([np.sum(spectrum[mask]) for mask in MASKS])


def decibels(value):
    if value <= 0:
        return None
    return round(float(10 * np.log10(value)), 2)


def spectrum(x, floor):
    powers = band_powers(x)
    return {"fraction_dB": [decibels(p / np.sum(powers)) for p in powers],
            "above_quiet_by_6dB": [bool(q > 0 and p >= q * 10**0.6) for p, q in zip(powers, floor)]}


def near_pitch(x, midi):
    expected = 440 * 2 ** ((midi - 69) / 12)
    frequencies = np.fft.rfftfreq(65536, 1 / RATE)
    allowed = np.where((frequencies >= expected * 2**(-1/12)) &
                       (frequencies <= expected * 2**(1/12)))[0]
    energy = abs(np.fft.rfft((x - np.mean(x)) * HANN, 65536)) ** 2
    index = allowed[np.argmax(energy[allowed])]
    return round(expected, 2), round(float(frequencies[index]), 2)


def electric_events(annotation, x, single_note):
    tree = ElementTree.fromstring(annotation)
    entries = list(tree.findall("./transcription/event"))
    spans = [(float(e.findtext("onsetSec")), float(e.findtext("offsetSec"))) for e in entries]
    events = []
    for i, e in enumerate(entries):
        start, stop = spans[i]
        if stop - start < 0.2 or any(j != i and a < start + 0.2 and b > start for j, (a, b) in enumerate(spans)):
            continue
        onset = start
        if single_note:
            # These isolated-file annotations often say 0.200 s. Align to the first audible rise.
            hop = 88
            low = max(0, round((start - 0.08) * RATE))
            high = round((start + 0.08) * RATE)
            levels = [rms(x[j:j+hop]) for j in range(low, high, hop)]
            threshold = max(8*rms(x[:LENGTH]), 0.04*max(levels))
            crossing = next((k for k, level in enumerate(levels) if level > threshold), None)
            if crossing is None:
                continue
            onset = (low + hop * crossing) / RATE
        events.append({"onset_s": round(onset, 6), "annotated_onset_s": start,
                       "midi": int(e.findtext("pitch")), "string": int(e.findtext("stringNumber")),
                       "fret": int(e.findtext("fretNumber")), "excitation": e.findtext("excitationStyle")})
    return events, len(entries)


def acoustic_events(annotation, x):
    # The chord file locates the music after the muted count-in. It provides no note onsets.
    beat_rows = [line.split(",", 1) for line in annotation.decode("utf-8-sig").splitlines()]
    music_start = float(beat_rows[0][0])
    music_stop = float([time for time, label in beat_rows if "." in label][-1])
    # Positive changes in spectral magnitude find sharp new attacks. Align to frame start.
    frame, hop = 512, 128
    start = round(music_start * RATE)
    stop = min(len(x), round(music_stop * RATE))
    frames = np.lib.stride_tricks.sliding_window_view(x[start:stop], frame)[::hop]
    magnitude = abs(np.fft.rfft(frames * np.hanning(frame)))
    delta = np.maximum(np.diff(magnitude, axis=0), 0)
    flux = np.r_[0., delta[:, 2:].sum(axis=1)]
    candidates = []
    max_flux = float(np.max(flux))
    for k in range(20, len(flux) - 20):
        local = flux[k-20:k+21]
        if flux[k] == max(local) and flux[k] > max(4 * float(np.median(local)), 0.035 * max_flux):
            candidates.append(start + k * hop)
    eligible = [pos for i, pos in enumerate(candidates)
                if pos + round(0.2*RATE) <= (candidates[i+1] if i+1 < len(candidates) else stop)]
    events = [{"onset_s": round(pos / RATE, 6), "chord_passage": True} for pos in eligible]
    return events, len(candidates)


def measure_file(path, read):
    acoustic = path.startswith("dataset4/")
    isolated = path.startswith("dataset1/")
    ann_dir, suffix = ("annotation/chords", ".csv") if acoustic else ("annotation", ".xml")
    annotation_path = path.replace("/audio/", "/" + ann_dir + "/")[:-4] + suffix
    wave_bytes = read(path)
    ann = read(annotation_path)
    x, bits = read_pcm(wave_bytes)
    if acoustic:
        events, count = acoustic_events(ann, x)
        group = "Crafter GAE-8/N acoustic pickup"
    else:
        events, count = electric_events(ann, x, isolated)
        group = path.split("/")[1] if isolated else "Fender Strat lick " + TECHNIQUES[events[0]["excitation"]]
    # First 80 ms precedes all selected notes and precedes the control signal on the acoustic recordings.
    floor = band_powers(x[:LENGTH])
    quiet = rms(x[:LENGTH])
    rows = []
    for event in events:
        pos = round(event["onset_s"] * RATE)
        early = x[pos:pos+LENGTH]
        later = x[pos+round(0.12*RATE):pos+round(0.12*RATE)+LENGTH]
        if len(later) != LENGTH or min(rms(early), rms(later)) < max(8*quiet, 1e-6):
            continue
        if "midi" in event:
            event["annotated_fundamental_Hz"], event["late_peak_near_fundamental_Hz"] = near_pitch(later, event["midi"])
        event["early"] = spectrum(early, floor)
        event["late"] = spectrum(later, floor)
        rows.append(event)
    digest = lambda b: hashlib.sha256(b).hexdigest()
    return {"wav": path, "sha256": digest(wave_bytes), "annotation": annotation_path,
            "annotation_sha256": digest(ann), "group": group, "bits": bits,
            "quiet_rms_dBFS": decibels(quiet**2), "quiet_band_dBFS": [decibels(p) for p in floor],
            "clipped_samples": int(np.count_nonzero((x <= -1) | (x >= 1 - 2**(1-bits)))),
            "candidate_events": count, "event_pairs": len(rows), "events": rows}


def summarize(files):
    by_group = defaultdict(list)
    for file in files:
        by_group[file["group"]].append(file)
    result = []
    for group, clips in by_group.items():
        events = [row for clip in clips for row in clip["events"]]
        output = {"group": group, "files": len(clips), "event_pairs": len(events)}
        for stage in ("early", "late"):
            ratios = np.array([e[stage]["fraction_dB"] for e in events], dtype=float)
            gates = np.array([e[stage]["above_quiet_by_6dB"] for e in events])
            output[stage] = {"median_fraction_dB": list(np.median(ratios, axis=0).round(2)),
                             "largest_fraction_dB": list(np.max(ratios, axis=0)),
                             "above_quiet_by_6dB_count": gates.sum(axis=0).astype(int).tolist()}
        result.append(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "simulation/instrument-di-survey.json")
    args = parser.parse_args()
    with ExitStack() as stack:
        if args.source.is_dir():
            paths = [p.relative_to(args.source).as_posix() for p in args.source.rglob("*.wav")]
            read = lambda name: (args.source / name).read_bytes()
        else:
            archive = stack.enter_context(zipfile.ZipFile(args.source))
            paths = [n[len(ROOT)+1:] for n in archive.namelist() if n.startswith(ROOT + "/")]
            read = lambda name: archive.read(ROOT + "/" + name)
        paths = sorted(p for p in paths if selected(p))
        if len(paths) != 33:
            raise ValueError(f"Expected 33 selected WAV files, found {len(paths)}")
        files = [measure_file(p, read) for p in paths]
        description_hash = hashlib.sha256(read(DESCRIPTION)).hexdigest()
    result = {
        "dataset": "IDMT-SMT-GUITAR V2, Fraunhofer IDMT, Arndt Eppler, Christian Kehling, Andreas Männchen",
        "source": "https://zenodo.org/records/7544110", "doi": "10.5281/zenodo.7544110",
        "archive": ROOT + ".zip", "publisher_archive_md5": "06796e08731bccffaed6ae59361486e4",
        "acquisition": {"archive_size_bytes": 1329918978, "clip_and_annotation_HTTP_range_bytes": 11309707,
                        "clip_and_annotation_range_count": 42,
                        "procedure": "Read the ZIP end record and central directory. Request the 33 WAV and 33 annotation members by HTTP byte range. Verify each extracted member against its ZIP CRC-32. Retrieve the dataset-description PDF separately. Archive MD5 is the publisher value. WAV and annotation SHA-256 values are computed from the actual members.",
                        "license": "Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International; output contains numeric summaries and source identities only."},
        "method_source": DESCRIPTION + ", January 20, 2016, pp. 4–7 and 10–11",
        "method_source_sha256": description_hash,
        "recording": "Direct instrument outputs to audio interface line input. Dataset 1 M-Audio Fast Track Ultra Pro. Dataset 2 Tascam US-1641. Dataset 4 Steinberg UR22 or M-Audio Fast Track Pro. Microphone folder excluded.",
        "selection": "Sets 1 and 2 use archive numbering. Four pickup settings × six open strings plus 12th fret on high E. Three performances of one Fender lick. Two slow acoustic pieces (classical and folk).",
        "load_limit": "Cable capacitance, interface input impedance, absolute volt calibration, acoustic electronics revision and lick pickup switch setting are unavailable.",
        "sample_rate_Hz": RATE, "band_edges_Hz": BAND_EDGES,
        "ratio": "10 log10(sum of squared FFT magnitudes in band / sum from 20 Hz inclusive to 20 kHz exclusive). Hann taper. DC removed. FFT bin spacing 12.5 Hz. Higher bins omitted.",
        "timing": "Early 0–80 ms. Late 120–200 ms. Electric licks use publisher onsets, omit overlaps or annotations shorter than 200 ms. Isolated-note onsets refined ±80 ms by 2 ms RMS threshold (8× initial quiet RMS or 4% of maximum).",
        "acoustic_timing": "Use actual acoustic_pickup WAVs and their own chord CSV. Exclude the opening control signal. Use positive spectral flux peaks from 512-sample Hann frames every 128 samples. Require local maximum within ±20 frames, >4× local median and >3.5% of clip maximum. Omit events with another detected onset before 200 ms. These are transient/late chord-passage windows. Individual pitches and strings are unknown.",
        "quality": "Both windows must exceed 8× initial 80 ms quiet RMS (minimum 1e-6 full scale). Band gate compares the same band with the initial quiet period and flags ≥6 dB above it. A zero recorded noise floor is unavailable evidence and gives no above-noise flag. No noise subtraction. Median includes all qualified pairs, regardless of band gate. A band can contain transient or noise energy. No single bin identifies a pickup limit.",
        "pitch": "Expected Hz from XML MIDI note at A4=440 Hz. Late peak is the strongest FFT sample within ±1 semitone of the annotation (zero-padded FFT). It is a pitch cross-check with finite-window resolution.",
        "calibration": "Each ratio is relative to the same window. No amplifier watts, speaker response, absolute instrument voltage or occurrence probabilities are measured.",
        "group_summary": summarize(files), "files": files}
    if sum(f["event_pairs"] for f in files) == 0:
        raise ValueError("No eligible event pairs")
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(f"{len(files)} clips, {sum(f['event_pairs'] for f in files)} paired windows")


if __name__ == "__main__":
    main()
