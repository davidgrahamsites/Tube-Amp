"""Compare a rail-tracking input clamp to the CB-186 PA340 feedback fixture."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import check_compact_gain as compact

pa = compact.pa
PNP_SHA = "6c56762cb7a91a530c9d9cf92160b1a6e774c34d79c3016249bba2e2e6b080d5"


def feedback(deck, leakage, sign, capacitance, bottom, spread):
    deck = compact.original_corner(deck, leakage, sign, capacitance, bottom, spread)
    for arm, target, old in zip(compact.ARMS, compact.VALUES["71k5"], compact.VALUES["prior"]):
        deck = compact.change_arm(deck, arm, target / old)
    return deck


def circuit(deck, mode, models, gain):
    if mode == "grounded":
        return deck
    low = "local_neg" if mode == "reserve" else "neg15"
    if mode != "grounded_tracking":
        deck = pa.replace_line(deck, "XPOWER plus_err minus chiprail8 0 raw cc1 cc2 PA340",
                           f"XPOWER plus_err minus chiprail8 {low} raw cc1 cc2 PA340")
        for pin in ("plus", "minus"):
            deck = pa.replace_line(deck, f"Dlower_{pin}1 0 lo_{pin} DI_US1G",
                               f"Dlower_{pin}1 {low} lo_{pin} DI_US1G")
    if mode == "split":
        return deck
    deck = pa.replace_line(deck, "CIN2 cjoin plus 1u", "CIN2 cjoin input_plate 1u\nRinput_pad input_plate plus 2.2k")
    model = pa.vendor_model(models[3], PNP_SHA, "MMBT5401")
    if gain != 130:
        assert model.count("BF=130") == 1
        model = model.replace("BF=130", f"BF={gain}")
    network = f"""
Rtrack1 chiprail8 track_mid 220k
Rtrack2 track_mid track_ref 220k
Rtrack3 track_ref {low} 100k
Vcollector collector {low} 0
Qguard collector track_ref emitter MMBT5401
Rkeep emitter track_ref 47k
Dreverse track_ref emitter DI_BAV199
DpinP plus emitter DI_BAV199
DpinN minus emitter DI_BAV199
{model}
"""
    if mode == "reserve":
        # Positive capacitor terminal at ground. ESR and effective capacitance are test assumptions.
        network += "Dreserve local_neg neg15 DI_US1G\nRreserve local_neg reservoir 0.3\nCreserve reservoir 0 80u\n"
    return pa.replace_line(deck, ".end", network + ".end")


def audio(job):
    models, mode, hz, sign, cap = job
    def corner(*args):
        return circuit(feedback(*args), mode, models, 130)
    with patch.object(pa, "capacitor_corner", corner):
        row = pa.measure((*models[:3], True, 2, "both", 300, hz), capacitor=(10, sign, cap, 267, .02515))
    assert row["complete"]
    return dict(circuit=mode, frequency_Hz=hz, resistor_corner=sign, cap_uF=cap,
                gain_error_dB=row["gain_error_dB"], pa_THD_pct=row["PA"]["thd_pct"],
                receiver_THD_pct=row["receiver"]["thd_pct"], audio_pass=row["audio_pass"],
                deck_sha256=row["deck_sha256"])


def fault(job, *, mute_delay_us=0, tracking_detail=False, input_observations=()):
    models, mode, site, us, sign, gain, mute, stop_ms, refine = job
    deck = pa.build((*models[:3], True, 2, "both", 320, 0))
    assert ".temp 85" in deck.splitlines()
    deck = circuit(feedback(deck, 10, sign, 12.5*(1+.1*sign), 267, .02515), mode, models, gain)
    end = .001 + us * 1e-6
    fall = f"PWL(0 320 1m 320 {end:.9f} 0)"
    main = "VREC supply 0 PWL(0 320 1m 320 2m 0)"
    if site in ("shared", "shared_both"):
        deck = pa.replace_line(deck, main, "VREC supply 0 " + fall)
    else:
        deck = pa.replace_line(deck, main, "VREC supply 0 320")
        if site in ("pin", "pin_both", "pin_to_negative"):
            if site == "pin_to_negative":
                fall = f"PWL(0 320 1m 320 {end:.9f} -15)"
            deck = pa.replace_line(deck, "VHV8 supply chiprail8 0", "VHV8 chiprail8 0 " + fall)
        if site == "pin_to_reserve":
            assert mode == "reserve"
            # Impose closure of the pin-to-pin span. Short-circuit current and
            # heating are outside this voltage-trajectory fixture.
            deck = pa.replace_line(deck, "VHV8 supply chiprail8 0",
                                   f"Vspan_env span_env 0 PWL(0 1 1m 1 {end:.9f} 0)\n"
                                   "Bpin_span chiprail8 0 V=320*v(span_env)+(1-v(span_env))*v(local_neg)")
    if site in ("shared_both", "pin_both", "auxiliary"):
        deck = pa.replace_line(deck, "VNEG neg15 0 -15", f"VNEG neg15 0 PWL(0 -15 1m -15 {end:.9f} 0)")
    if mute != "idle":
        # Commands exercise the existing two SiC shunts. The onset is an imposed timing control.
        value = "0" if mute == "preclosed" else "PWL(0 -18 1m -18 1.0001m 0)"
        if mute_delay_us:
            assert mute == "at_fault" and mute_delay_us > 0
            onset = .001 + mute_delay_us * 1e-6
            value = f"PWL(0 -18 {onset:.10f} -18 {onset+.1e-6:.10f} 0)"
        for suffix in ("", "B20"):
            old = f"Vctl13{suffix} cmd13{suffix} island13{suffix} -18"
            deck = pa.replace_line(deck, old, old.rsplit(" ", 1)[0] + " " + value)
    names = ["plus", "minus", "chiprail8", "neg15", "fx_return", "cap_internal", "preout", "cjoin"]
    protected = mode in ("tracking", "reserve", "grounded_tracking")
    if protected:
        names.extend(("track_ref", "emitter", "input_plate"))
    if mode == "reserve":
        names.append("local_neg")
    names.extend(input_observations)
    sp = pa.pedal.gain.sp
    sp.load(deck)
    sp.cmd("save " + " ".join(f"v({node})" for node in names) + " vneg#branch" + (" vcollector#branch" if protected else ""))
    step = (0.5 if us == 8 else 8) / refine
    sp.cmd(f"tran 1u {stop_ms}m 0 {step}u")
    t = np.array(sp.vector("time"))
    assert t.size and np.all(np.diff(t) > 0) and t[-1] >= stop_ms * .001 * (1-1e-8)
    v = {name: np.array(sp.vector(f"v({name})")) for name in names}
    assert all(np.isfinite(x).all() for x in v.values())
    pos, neg, hi = v["plus"], v["minus"], v["chiprail8"]
    lo = np.zeros_like(hi) if mode in ("grounded", "grounded_tracking") else v["local_neg" if mode == "reserve" else "neg15"]
    assert abs(hi[0] - 320) < .001
    target = {"auxiliary": 320, "pin_to_negative": -15, "pin_to_reserve": lo[-1]}.get(site, 0)
    assert abs(hi[-1]-target) < .001 and abs(v["neg15"][-1] - (0 if site in ("shared_both","pin_both","auxiliary") else -15)) < .001
    cm = (pos + neg)/2
    powered = hi-lo >= 20
    receiver = np.abs(v["fx_return"]-v["fx_return"][0])
    plus_excess, minus_excess = pos-hi, neg-hi
    peak = int(np.argmax(cm-hi))
    def val(n):
        return round(float(n), 7)
    row = dict(circuit=mode, fault=site, fall_us=us, resistor_corner=sign, beta_parameter=gain,
               mute_command=mute, stop_ms=stop_ms, max_step_us=step, deck_sha256=sha256(deck.encode()).hexdigest(),
               upper_CM_excess_V=val(max(cm-hi)), lower_CM_margin_V=val(min(cm-lo)),
               max_pin_upper_excess_V=val(max(max(plus_excess),max(minus_excess))),
               min_pin_lower_margin_V=val(min(min(pos-lo),min(neg-lo))),
               powered_upper_CM_excess_V=val(max((cm-hi)[powered])), max_diff_V=val(max(abs(pos-neg))),
               max_span_V=val(max(hi-lo)), receiver_change_V=val(max(receiver)),
               neg_supply_peak_mA=val(1000*max(abs(np.array(sp.vector("vneg#branch"))))),
               peak_time_ms=val(1000*t[peak]), upper_rail_at_peak_V=val(hi[peak]),
               positive_input_at_peak_V=val(pos[peak]), negative_input_at_peak_V=val(neg[peak]),
               feedback_cap_at_peak_V=val(v["cap_internal"][peak]), final_lower_supply_V=val(lo[-1]))
    if protected:
        ic = np.array(sp.vector("vcollector#branch"))
        row.update(collector_peak_mA=val(1000*max(abs(ic))), max_EC_V=val(max(v["emitter"]-lo)),
                   max_reverse_EB_V=val(max(v["track_ref"]-v["emitter"])),
                   collector_power_peak_W=val(max((v["emitter"]-lo)*ic)),
                   max_input_feed_mA=val(1000*max(abs((v["input_plate"]-pos)/2200))),
                   max_pin_diode_reverse_V=val(max(max(v["emitter"]-pos),max(v["emitter"]-neg))))
        if tracking_detail:
            point = int(np.argmax(np.maximum(plus_excess, minus_excess)))
            row["pin_peak"] = {n:val(v[n][point]) for n in ("plus", "minus", "track_ref", "emitter", "chiprail8")}
            row["pin_peak"].update(time_ms=val(1000*t[point]), lower_pin_V=val(lo[point]))
            row["final_upper_pin_excess_V"] = val(max(pos[-1], neg[-1])-hi[-1])
    if input_observations:
        point = int(np.argmax(np.maximum(plus_excess, minus_excess)))
        row["input_peak"] = {n:float(v[n][point]) for n in ("plus", "minus", "chiprail8", *input_observations)}
        row["input_peak"].update(time_s=float(t[point]), lower_supply_V=float(lo[point]))
        low_point = int(np.argmin(np.minimum(pos-lo, neg-lo)))
        row["input_low_point"] = {n:float(v[n][low_point]) for n in ("plus", "minus", "chiprail8", *input_observations)}
        row["input_low_point"].update(time_s=float(t[low_point]), lower_supply_V=float(lo[low_point]))
        row["observation_ranges_V"] = {n:[float(np.min(v[n])),float(np.max(v[n]))] for n in input_observations}
        row["minimum_span_V"] = float(np.min(hi-lo))
        row["final_pin_V"] = {n:float(v[n][-1]) for n in ("plus", "minus", "chiprail8", *input_observations)}
        row["final_pin_V"]["lower_supply"] = float(lo[-1])
        row["raw_upper_excess_V"] = float(np.max(np.maximum(plus_excess, minus_excess)))
        row["raw_lower_margin_V"] = float(np.min(np.minimum(pos-lo, neg-lo)))
    sp.cmd("destroy all")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic", "us1g", "bav199", "mmbt5401"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    models = (args.sic, args.us1g, args.bav199, args.mmbt5401)
    faults = [(models, mode, site, us, sign, 130, "idle", 8, 1)
              for mode, site, us, sign in product(("grounded","split","tracking","reserve"),("shared","pin"),(8,1000),(-1,1))]
    faults += [(models, mode, site, us, sign, 130, "idle", 8, 1)
               for mode,site,us,sign in product(("tracking","reserve"),("shared_both","pin_both","auxiliary"),(8,1000),(-1,1))]
    faults += [(models,"tracking","pin_to_negative",us,sign,130,"idle",8,1) for us,sign in product((8,1000),(-1,1))]
    faults += [(models,"tracking",site,us,sign,50,"idle",8,1) for site,us,sign in product(("shared","pin"),(8,1000),(-1,1))]
    faults += [(models,"tracking","pin",8,sign,130,command,8,1) for sign,command in product((-1,1),("preclosed","at_fault"))]
    faults += [(models,"reserve","pin_both",1000,1,130,"idle",100,1),
               (models,"tracking","pin",8,1,130,"idle",8,4)]
    tones = [(models,mode,hz,sign,cap) for mode,hz,sign,cap in product(("tracking","reserve"),(20,1000,20000),(-1,1),(11.25,13.75))]
    with ProcessPoolExecutor(max_workers=3) as pool:
        transient = list(pool.map(fault, faults))
        loaded = list(pool.map(audio, tones))
    result = dict(checkpoint="CB-189", initial_PA_positive_V=320, temperature_C=85, source_models={p.name:sha256(p.read_bytes()).hexdigest() for p in models},
                  faults=transient, audio=loaded, hardware_verified=False, layout_adopted=False)
    args.output.write_text(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    main()
