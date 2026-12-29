"""Compare the T04 powered output and signal-path receipts at their stated interfaces."""
import json
from hashlib import sha256
from math import log10
from pathlib import Path

SIM = Path(__file__).resolve().parents[1] / "simulation"


def distortion_curve(primary, extensions):
    """Verify settled brackets against the saved voltages and final windows."""
    brackets = {"1": [], "5": []}
    for data in [primary, *extensions]:
        assert data["initial_rated_deck_sha256"] == primary["anchor"]["deck_sha256"]
        rows = data["rows"]
        assert len(rows) >= 3 and rows[0]["drive_mVpk"] == rows[-1]["drive_mVpk"]
        by_drive = {}
        for row in rows[:-1]:
            a, b = row["windows"]
            settled = abs(a["power_W"] - b["power_W"]) <= .025 and abs(a["distortion_pct"] - b["distortion_pct"]) <= .025
            assert settled == row["settled"]
            by_drive[row["drive_mVpk"]] = row
        ascending = sorted(by_drive)
        for limit, crossings in data["threshold_brackets"].items():
            for cross in crossings:
                lo, hi = cross["drive_mVpk"]
                assert ascending.index(hi) == ascending.index(lo) + 1
                assert by_drive[lo]["settled"] and by_drive[hi]["settled"]
                points = [by_drive[v]["windows"][-1] for v in (lo, hi)]
                powers = [p["power_W"] for p in points]
                thd = [p["distortion_pct"] for p in points]
                assert powers == cross["fundamental_W"] and thd == cross["THD_pct"]
                assert (thd[0] - float(limit)) * (thd[1] - float(limit)) <= 0
                brackets[limit].append(powers)
    # Use the same finite-level reference at both mains inputs.
    ordered = sorted(primary["rows"][:-1], key=lambda r: r["drive_mVpk"])
    reference = ordered[0]
    assert reference["drive_mVpk"] == 2 and reference["settled"]
    reference_w = reference["windows"][-1]["power_W"]
    compression = []
    for row in ordered:
        watts = row["windows"][-1]["power_W"]
        gain_change = 10 * log10(watts / reference_w) - 20 * log10(row["drive_mVpk"] / 2)
        compression.append((watts, gain_change, row["settled"]))
    knees = [[a[0], b[0]] for a, b in zip(compression, compression[1:])
             if a[2] and b[2] and a[1] > -1 >= b[1]]
    rated = primary["rows"][0]["windows"][-1]
    assert abs(rated["power_W"] - primary["anchor"]["power_W"]) < .025
    assert abs(rated["distortion_pct"] - primary["anchor"]["distortion_pct"]) < .025
    return dict(brackets_W=brackets, compression_1dB_W=knees, rated_ports_Vpk=rated["ports_Vpk"])


def audit():
    sources = {}

    def read(stem):
        file = SIM / (stem + ".json")
        sources[file.name] = sha256(file.read_bytes()).hexdigest()
        return json.loads(file.read_text())

    interface = read("output-tap-interface")
    assert {r["tap_ohm"] for r in interface["taps"]} == {4, 8, 16}
    assert {"R31.1", "T2.4", "S3.1"} <= set(interface["pins"]["4_ohm"]["pins"])
    rating = {}
    for name in ("hot-rated-protection", "hot-rated-protection-nominal-high"):
        data = read(name)
        assert data["complete"] and data["trim_ohm"] == 21000 and data["winding"]["accepted"]
        for case in data["rows"]:
            r = case["assessment"]
            assert case["matched"] and r["matched_clean_power"] and r["rated_permitted"]
            assert abs(r["power_W"] - 25) <= .025 and r["distortion_pct"] < 5
            assert min(r["slow_margin_A"], r["fast_margin_A"]) > 0
            assert len(case["calibrated_input_cases"]) == 6 and r["mains_V"] not in rating
            rating[r["mains_V"]] = r
    assert sorted(rating) == [108, 120, 132, 198, 220, 242]

    selector = read("powered-output-selector")
    taps = {r["tap_ohm"]: r for r in selector["rows"]}
    assert set(taps) == {4, 8, 16} and selector["input_mVpk"] == rating[198]["input_mVpk"]
    for tap, row in taps.items():
        s = row["speaker"]
        assert abs(s["speaker_Vpk"] / s["load_Apk"] - tap) < 1e-5
        assert abs(s["real_fundamental_W"] - .5 * s["speaker_Vpk"] * s["load_Apk"]) < 1e-5
        assert row["permitted_by_winding_monitor"]
    assert abs(taps[8]["speaker"]["real_fundamental_W"] - rating[198]["power_W"]) <= .025

    feedback = read("hot-feedback-envelope")
    tolerances = read("hot-feedback-tolerances")
    assert feedback["cold_decks_reproduced"] == 162
    assert {r["mains_V"] for r in feedback["rows"]} == set(rating)
    assert {r["mains_V"] for r in tolerances["rows"]} == set(rating)
    corners = [c["overall"] for r in tolerances["rows"] for c in r["corners"]]
    assert len(corners) == 24 and all(c["count"] == 162 for c in corners)
    assert all(c["min_gain_margin_dB"] >= 10 and c["min_unity_angle_deg"] >= 45 for c in corners)
    assert max(c["max_peak_dB"] for c in corners) > 3

    channel = read("channel-loop-envelope")
    assert {r["channel"] for r in channel["front"]} == {"clean", "dirty"}
    assert {r["route"] for r in channel["front"]} == {"normal", "unity_pedal", "independent_return"}
    assert all({82.4, 1000, 5000, 10000, 20000} == {p["hz"] for p in r["points"]} for r in channel["front"])
    assert {(r["rail_V"], r["feedback_corner"]) for r in channel["receiver"]} == {(300, -1), (300, 1), (320, -1), (320, 1)}
    receiver_gain = [r["windows"][-1]["fx_return"]["Vpk"] / r["input_Vpk"] for r in channel["receiver"]]
    burst = read("return-overload-replay")
    assert burst["source"]["hz"] == 5000 and len(burst["source"]["tip_V"]) == 256
    overload = [c["fx_return"] for c in burst["comparisons"]]
    assert all(r["relative_rms_shape_error"] < .01 for r in overload)

    curves = {}
    for v in (198, 220):
        stem = f"hot-output-curve-{v}"
        if (SIM / (stem + ".json")).exists():
            primary = read(stem)
            assert primary["anchor"]["deck_sha256"] == rating[v]["deck_sha256"]
            extensions = [read(stem + suffix) for suffix in ("-low-drive", "-minimum")
                          if (SIM / (stem + suffix + ".json")).exists()]
            curve = distortion_curve(primary, extensions)
            p = curve["rated_ports_Vpk"]
            assert min(receiver_gain) <= p["fx_return"] / p["jack_tip"] <= max(receiver_gain)
            curves[v] = curve
    found = sum(bool(b) for c in curves.values() for b in c["brackets_W"].values())
    return dict(scope="T04 simulated output and loop interface; T17 covers unpowered inspection and T18 covers powered commissioning.",
                verified_distortion_thresholds=found, required_distortion_thresholds=4, curves=curves,
                powered_mains_conditions=sorted(rating), selector_loads_ohm=sorted(taps),
                receiver_gain_range=[min(receiver_gain), max(receiver_gain)],
                strong_return_range_V=[min(r["min_V"] for r in overload), max(r["max_V"] for r in overload)],
                trial_minimum_gain_margin_dB=min(c["min_gain_margin_dB"] for c in corners),
                trial_minimum_phase_margin_deg=min(c["min_unity_angle_deg"] for c in corners),
                voltage_screen_misses=sum(c["count"] - c["pass_all"] for c in corners), source_sha256=sources)


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
