"""Replay the auxiliary supply with one or two LM1875 return-winding drivers."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import pi
from unittest.mock import patch

from fused_bank_feed import FEEDS
from reservoir_delivery import RESULTS, rectifier_jobs
import screen_envelope
from trench_bridge_feed import test
from trench_foil_feed import envelope


def simulate_supply(original, wiring, route, current, feeds=FEEDS):
    case, mode, profile, curve, *rest = original
    if route == "regulated":
        profile = dict(profile, audio_each_rail_A=profile["audio_each_rail_A"]+current)
    if route == "raw":
        case = dict(case, charger_input_A_each=case["charger_input_A_each"]+current,
                    negative_charger_A=case["negative_charger_A"]+current)
    job = (case, mode, profile, curve, *rest)
    source = screen_envelope.deck
    def circuit(contract, scenario, step):
        deck = source(contract, scenario, step)
        if current:
            options = "reltol=1e-7 abstol=1e-11 vntol=1e-8"
            assert deck.count(options) == 1
            deck = deck.replace(options,"reltol=1e-9 abstol=1e-13 vntol=1e-10")
        return deck
    original_currents = screen_envelope.currents
    def rail_currents(contract, load):
        regulators, pos, neg = original_currents(contract, load)
        if route == "positive_regulated":
            regulators["U6"] += current
            pos += current
        return regulators, pos, neg
    with patch.object(screen_envelope, "deck", circuit), patch.object(screen_envelope, "currents", rail_currents):
        return test((job, wiring.get("winding_C",75), wiring["lead"], wiring["delivery"]), bridge_arms=wiring["arms"],
                    charge_common=wiring["common"], feed_options=feeds, positive_raw_iq_A=wiring.get("iq_A",.0034),
                    series_loss_ohm=wiring.get("series_ohm",.24), u4_sink_K_W=wiring.get("sink_K_W",2.1),
                    shared_sink_K_W=wiring.get("shared_sink_K_W",3.10))


def replay(args):
    original, expected, wiring, name, route, current = args
    row = simulate_supply(original, wiring, route, current)
    feed = row["feed_trials"]["7.8"]
    if not current:
        assert row["deck_sha256"] == expected["deck_sha256"]
        assert abs(feed["U4_min_V"] - expected["feed_trials"]["7.8"]["U4_min_V"]) < 1e-6
    for side in ("IP", "IN"):
        added = 0. if side == "IN" and route == "positive_regulated" else current
        assert abs(row["load_A"][side] - expected["load_A"][side] - added) < 1e-6
    u4 = feed["U4_min_V"] - .0034*.24
    checks = dict(control_input=u4 >= 13, positive_raw=row["board_positive_min_V"] >= 16,
                  negative_raw=row["board_negative_min_V"] >= 17.5, winding=row["winding_rms_A"] <= 3.33,
                  common_cooling=max(feed["junction_C"].values()) <= 97)
    allocation = (dict(extra_positive_A=current, extra_negative_A=0.) if route == "positive_regulated"
                  else dict(extra_each_rail_A=current))
    return dict(driver=name, supply=route, **allocation, mains_V=row["mains_V"],
                origin_control_sha256=expected["deck_sha256"], loaded_deck_sha256=row["deck_sha256"],
                U4_input_V=u4, positive_raw_min_V=row["board_positive_min_V"],
                negative_raw_min_magnitude_V=row["board_negative_min_V"], winding_rms_A=row["winding_rms_A"],
                junction_C=feed["junction_C"], peak_KCL_residual_A=row["kcl_error_A"],
                checks=checks, all_pass=all(checks.values()))


def limiting_corners(base, fused, mesh):
    wiring_case, = [r for r in fused["scenarios"] if r["name"] == "2 A delivery and 10 A charge"]
    arms, common, loads = envelope(mesh)
    lead = wiring_case["external_ohm_per_branch"]
    delivery = tuple(r+lead+f for r,f in zip(loads, (.22,.22,0.),strict=True))
    wiring = dict(arms=arms, common=tuple(r+.036 for r in common), lead=lead, delivery=delivery)
    assert wiring_case["delivery_fuse_ohm_each"] == .22 and wiring_case["charge_fuse_ohm_each"] == .036
    # Replay the original worst U4 headroom and junction cases. Use their
    # exact indices in the original deterministic job list and verify deck hashes.
    control = base["rows"]
    indices = [min(range(len(control)),key=lambda i:control[i]["feed_trials"]["7.8"]["U4_min_V"]),
               max(range(len(control)),key=lambda i:max(control[i]["feed_trials"]["7.8"]["junction_C"].values()))]
    jobs = rectifier_jobs()
    assert len(jobs) == len(control) and indices[0] != indices[1]
    return [(jobs[i],control[i],wiring) for i in indices]


def main():
    window = RESULTS.parents[1]/"simulation/transformer-return-window.json"
    sources = [window, RESULTS/"dual-cutoff-feed.json", RESULTS/"fused-bank-feed.json", RESULTS/"repacked-bank-copper.json"]
    screen, base, fused, mesh = [json.loads(p.read_text()) for p in sources]
    winding, = [r for r in screen["candidates"] if r["configuration"].startswith("Hammond")]
    peak = max(r["load_only_leg_Apk"] for r in winding["sine_rows"])
    flux = max(r["high_winding_range_Vpk"][1] for r in screen["strong_sines"] if r["Hz"] == 20)
    steady = .070 + peak/pi
    trials = [("control","none",0.), ("one IC, idle","regulated",.070),
              ("one IC, strong sine","regulated",steady), ("two ICs, strong sine","regulated",2*steady),
              ("one IC, strong sine","raw",steady)]
    corners = limiting_corners(base, fused, mesh)
    with ProcessPoolExecutor(max_workers=2) as workers:
        rows = list(workers.map(replay, [(*corner,*trial) for trial in trials for corner in corners]))
    out = dict(checkpoint="CB-379",hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
               driver="TI LM1875T/NOPB",manufacturer="https://www.ti.com/lit/ds/symlink/lm1875.pdf",
               assumed_quiescent_A=.070, winding_load_peak_A=peak, class_B_each_rail_A=peak/pi,
               strong_single_IC_estimated_rail_input_W_at_15V=30*steady,
               low_frequency_high_winding_rms_V=flux/2**.5, forward_rated_voltage_per_freq_Vs=(10*8000)**.5/30,
               scope="Two exact CB-148 limiting source cases with steady average class-B sine-current estimates. TI 70 mA typical at ±25 V is a scenario at the other supply voltages. Existing charger and mute allocations retained. No device SOA, winding magnetization, leakage, HF filtering, burst reservoir or startup qualification.",
               rows=rows)
    (RESULTS/"return-transformer-drive.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
