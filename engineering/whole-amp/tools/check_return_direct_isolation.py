"""CB-444. Replay the loaded direct return with local rail storage and muted input transfer."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

from check_pa_input_transfer import SIM, test as old_control, tracking, transfer_circuit

SITES = ("shared", "shared_both", "auxiliary", "pin", "pin_both", "pin_to_reserve")
LOCAL = ("pin", "pin_both", "pin_to_reserve")
CONTACT_DATE = .001
REFERENCES = {
    "ten_percent": (450e3, 50e3, 1e-9, 9e-9),
    "midrail": (250e3, 250e3, 4.7e-9, 4.7e-9),
}
SAVED_NODES = ("supply", "chiprail8", "local_neg", "plus", "minus", "branch_plus", "branch_minus",
               "mute_ref", "fx_return", "cap_internal", "cmd13", "island13", "preout")
CHANGE = tracking.pa.replace_line


def replace_part(deck, part, value):
    line, = [s for s in deck.splitlines() if s.startswith(part + " ")]
    return CHANGE(deck, line, line.rsplit(" ", 1)[0] + " " + str(value))


def local_supply(deck, site):
    # External feed-terminal collapses have no imposed PA+ voltage. Derive it from storage
    # and PA loading. Conversely, the archive's local fault *prescribes* PA+ independently.
    # A parallel capacitor or upstream impedance cannot alter a prescribed voltage.
    real_short = site.startswith("resistive_short")
    if site in LOCAL:
        if site == "pin_to_reserve":
            fault = ("Vspan_env span_env 0 PWL(0 1 1m 1 0.001008000 0)\n"
                     "Bpin_span chiprail8 0 V=320*v(span_env)+(1-v(span_env))*v(local_neg)")
        else:
            fault = "VHV8 chiprail8 0 PWL(0 320 1m 320 0.001008000 0)"
        return CHANGE(deck, "VHV8 supply chiprail8 0", fault)
    elements = ["Dfeed feed_terminal pa_anode DI_US1G", "Vfeed pa_anode chiprail8 0",
                "Rhold chiprail8 hold_cap 0.3", "Chold hold_cap 0 1u"]
    if real_short:
        elements += ["Rfeed supply feed_terminal 1360", "Vfixture_precharge precharge 0 320",
                     "Vfixture_enable prep 0 PWL(0 1 0.999999m 1 1m 0)",
                     ".model FIXTURE_CHARGE SW(Ron=0.01 Roff=1e12 Vt=0.5 Vh=0.05)",
                     "Sfixture_precharge precharge feed_terminal prep 0 FIXTURE_CHARGE",
                     "Vfault_env env 0 PWL(0 0 1m 0 1.008m 1)",
                     "Vshort_meas chiprail8 short_a 0"]
        target = "local_neg" if site.endswith("reserve") else "0"
        elements.append(f"Bshort short_a {target} I=V(short_a,{target})*(1n+9.999999999*V(env))")
    else:
        elements.append("Vterminal supply feed_terminal 0")
    return CHANGE(deck, "VHV8 supply chiprail8 0", "\n".join(elements))


def build(models, site, ref, sign, skew):
    base = tracking.pa.build((*models[:3], True, 2, "both", 320, 0))
    deck = transfer_circuit(tracking.feedback(base, 10, sign, 12.5*(1+.1*sign), 267, .02515),
                            "reserve", models, 130, variant="transfer")
    assert ".temp 85" in deck.splitlines()
    fall = "PWL(0 320 1m 320 0.001008000 0)"
    source = fall if site.startswith("shared") else ("340" if site.startswith("resistive_short") else "320")
    deck = CHANGE(deck, "VREC supply 0 PWL(0 320 1m 320 2m 0)", "VREC supply 0 " + source)
    deck = local_supply(deck, site)
    if site in ("auxiliary", "shared_both", "pin_both"):
        deck = CHANGE(deck, "VNEG neg15 0 -15", "VNEG neg15 0 PWL(0 -15 1m -15 0.001008000 0)")
    for suffix in ("", "B20"):
        old = f"Vctl13{suffix} cmd13{suffix} island13{suffix} -18"
        deck = CHANGE(deck, old, old.rsplit(" ", 1)[0] + " PWL(0 -18 0.0010013690 -18 0.0010014690 0)")
    return reference_network(deck, ref, skew)


def reference_network(deck, ref, skew):
    # The physical divider always takes bias from the PA side of the new blocking diode.
    old, = [s for s in deck.splitlines() if s.startswith("RB1 supply ")]
    deck = CHANGE(deck, old, old.replace("supply", "chiprail8"))
    rt, rb, ct, cb = REFERENCES[ref]
    # Oppose DC resistor fraction and instantaneous capacitor fraction at both extreme signs.
    # Selected 0.1% resistors and 1% capacitors, independently per element.
    parts = (("Rtransfer_top", rt*(1-skew*.001)), ("Rtransfer_bottom", rb*(1+skew*.001)),
             ("Ctransfer_top", ct*(1-skew*.01)), ("Ctransfer_bottom", cb*(1+skew*.01)))
    for part, value in parts:
        deck = replace_part(deck, part, value)
    return deck


def audio_case(job):
    models, hz, sign = job
    # Use the CB-372 minimum loaded feed voltage at the input of the proposed diode.
    low_feed = 301.6503813474404
    def add_candidate(base, *corner):
        deck = transfer_circuit(tracking.feedback(base, *corner), "reserve", models, 130, variant="transfer")
        return reference_network(local_supply(deck, "playing"), "midrail", 0)
    with patch.object(tracking.pa, "capacitor_corner", add_candidate):
        result = tracking.pa.measure((*models[:3], True, 2, "both", low_feed, hz),
                                     capacitor=(10, sign, 12.5*(1+.1*sign), 267, .02515))
    fields = ("frequency_Hz", "corner_sign", "complete", "attempts", "deck_sha256", "audio_pass",
              "gain_error_dB", "PA", "receiver", "max_differential_V")
    return {key: result[key] for key in fields if key in result}


def pulse_at(time, value, index):
    return dict(value_V=float(value[index]), us_from_fault=float((time[index]-CONTACT_DATE)*1e6))


def measure(job):
    models, site, ref, sign, skew, stop, step, *options = job
    rail_diode = bool(options and options[0])
    deck = build(models, site, ref, sign, skew)
    if rail_diode:
        deck = CHANGE(deck, ".end", "Drail_reverse local_neg chiprail8 DI_US1G\n.end")
    sp = tracking.pa.pedal.gain.sp
    sp.load(deck)
    extra = []
    if site not in LOCAL:
        extra += ["v(hold_cap)", "v(feed_terminal)", "vfeed#branch"]
    real_short = site.startswith("resistive_short")
    if real_short:
        extra.append("vshort_meas#branch")
    sp.cmd("save " + " ".join([f"v({n})" for n in SAVED_NODES] + extra))
    sp.cmd(f"tran 1u {stop}m 0 {step}u")
    t = np.array(sp.vector("time"))
    assert t[-1] >= stop*.001*(1-1e-8) and np.all(np.diff(t) > 0), (job[1:], t[-1], sp.logs[-5:])
    v = {n: np.array(sp.vector(f"v({n})")) for n in SAVED_NODES}
    assert all(np.isfinite(w).all() for w in v.values())
    p, m, hi, lo = (v[n] for n in ("plus", "minus", "chiprail8", "local_neg"))
    cm, span = (p+m)/2, hi-lo
    cmlo, cmhi = cm-lo, hi-cm
    pinlo, pinhi = np.minimum(p,m)-lo, hi-np.maximum(p,m)
    rx = np.abs(v["fx_return"]-v["fx_return"][0])
    operating = (cmlo >= 12) & (cmhi >= 12) & (span >= 20) & (span <= 350)
    playing = v["cmd13"]-v["island13"] < -10.05
    departures = np.flatnonzero(~operating)
    def extent(values):
        return [float(np.min(values)), float(np.max(values))]
    row = dict(fault=site, reference=ref, reverse_supply_diode=rail_diode, old_feedback_resistor_corner=sign, reference_skew=skew,
               stop_ms=stop, maximum_step_us=step, deck_sha256=sha256(deck.encode()).hexdigest(),
               samples=len(t), initial_supply_pin_V=float(hi[0]), final_supply_pin_V=float(hi[-1]),
               supply_pin_after_8us_V=float(np.interp(.001008,t,hi)), span_V=extent(span),
               common_mode_lower_margin_V=pulse_at(t,cmlo,np.argmin(cmlo)),
               common_mode_upper_margin_V=pulse_at(t,cmhi,np.argmin(cmhi)),
               individual_pin_lower_margin_V=pulse_at(t,pinlo,np.argmin(pinlo)),
               individual_pin_upper_margin_V=pulse_at(t,pinhi,np.argmin(pinhi)),
               max_abs_diff_V=float(np.max(np.abs(p-m))), receiver_change_peak_V=float(np.max(rx)),
               operating_CM_min_margin_while_playing_V=float(np.min(np.minimum(cmlo,cmhi)[playing])-12),
               first_departure_from_operating_window_us=(None if not len(departures) else
                                                         float((t[departures[0]]-CONTACT_DATE)*1e6)),
               final_external_nodes_V={n:float(v[n][-1]) for n in SAVED_NODES},
               initial_external_nodes_V={n:float(v[n][0]) for n in SAVED_NODES},
               common_mode_within_absolute_rails=bool(cmlo.min()>=0 and cmhi.min()>=0),
               both_pins_within_rails=bool(pinlo.min()>=0 and pinhi.min()>=0),
               differential_pass=bool(np.max(np.abs(p-m))<=16), quiet_receiver=bool(rx.max()<=.7))
    if site not in LOCAL:
        feed = np.array(sp.vector("vfeed#branch"))
        feed_v = np.array(sp.vector("v(feed_terminal)"))
        cap = np.array(sp.vector("v(hold_cap)"))
        row.update(initial_isolation_diode_current_mA=float(1000*feed[0]),
                   initial_isolation_diode_forward_V=float(feed_v[0]-hi[0]),
                   peak_isolation_diode_reverse_V=float(np.max(hi-feed_v)),
                   initial_hold_energy_mJ=float(.5e-3*cap[0]**2),
                   hold_cap_voltage_V=extent(cap))
    if real_short:
        # A matched charged pre-fault state is essential for a meaningful quiet-receiver comparison.
        before = t < CONTACT_DATE-.1e-6
        assert np.min(hi[before]) > 318 and np.max(hi[before]) < 321
        assert np.max(rx[before]) < .05
        fault_i = np.array(sp.vector("vshort_meas#branch"))
        row.update(peak_branch_current_A=float(np.max(np.abs(fault_i))),
                   peak_feed_current_A=float(np.max(np.abs(feed))),
                   lower_rail_potential_V=extent(lo),
                   fault_energy_through_stop_J=float(np.trapezoid(fault_i*(hi-lo if site.endswith("reserve") else hi),t)))
    sp.cmd("destroy all")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("sic", "us1g", "bav199", "mmbt5401"):
        parser.add_argument(key, type=Path)
    models = tuple(vars(parser.parse_args()).values())
    input_files = [SIM / n for n in ("pa-input-transfer.json","pa-transfer-excursion.json","pa-feed-negative-budget.json")]
    saved = json.loads(input_files[0].read_text())
    controls = []
    for site in LOCAL:
        archived, = [r for r in saved["rows"] if (r["circuit"],r["variant"],r["fault"]) == ("reserve","transfer",site)]
        replay = old_control((models,"reserve","transfer",site))
        assert replay["deck_sha256"] == archived["deck_sha256"]
        for name in ("raw_lower_margin_V","raw_upper_excess_V","receiver_change_V","max_diff_V"):
            assert abs(replay[name]-archived[name])<1e-4
        controls.append({n:replay[n] for n in ("fault","deck_sha256","raw_lower_margin_V","raw_upper_excess_V",
                                              "lower_CM_margin_V","upper_CM_excess_V","receiver_change_V","max_diff_V")})
    jobs = [(models,site,ref,1,0,8,.125) for site in SITES for ref in REFERENCES]
    jobs += [(models,site,"midrail",sign,skew,8,.125) for site in LOCAL for sign in (-1,1) for skew in (-1,1)]
    jobs += [(models,site,"midrail",1,0,175,1.) for site in ("shared","shared_both","pin_both")]
    jobs += [(models,site,"midrail",1,0,1.1,.025) for site in ("pin","pin_to_reserve")]
    jobs += [(models,"resistive_short_"+target,"midrail",1,0,8,.025) for target in ("ground","reserve")]
    jobs += [(models,site,"midrail",1,0,stop,step,True) for site,stop,step in
             (("shared_both",175,1.),("pin_both",175,1.),("pin_to_reserve",8,.125),
              ("resistive_short_reserve",8,.025))]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(measure,jobs))
        tones = list(pool.map(audio_case, [(models,hz,sign) for hz in (20,1000,20000) for sign in (-1,1)]))
    record = dict(checkpoint="CB-444", hardware_verified=False, layout_adopted=False, temperature_C=85,
        datasheet="https://www.apexanalog.com/resources/products/pa340u.pdf",
        manufacturer_limits="Rev D pp.4–5,12–13. Absolute common mode Vminus to Vplus, differential ±16 V, span 350 V. "
        "Operational common mode 12 V inside each rail and supply span at least 20 V. The 1 mA differential protection "
        "guidance applies to sources above 16 V differential. It supplies no over-rail common-mode allowance.",
        circuit="CB-376 full loaded loop. Four ideal break/terminate contacts (10 ohms, 1 Gohm, 10 pF). "
        "The two input branches open on the original imposed mute request after 1.369 us; pins transfer to a compensated "
        "divider. The original twin protected receiver shunts, 80 uF lower reserve, 4.3 V negative source and tracking "
        "guard remain. Added US1G and 1 uF effective positive capacitor with 0.3 ohm ESR; RB1 locally biased in every "
        "candidate. All three original control replays retain the unmodified CB-376 wiring. Input signal silent.",
        references={r:dict(zip(("top_resistor_ohm","bottom_resistor_ohm","top_cap_F","bottom_cap_F"),parts)) for r,parts in REFERENCES.items()},
        corners="Ratio skew independently opposes both arm resistors at ±0.1% and both capacitors at ±1%, in the "
                "direction that maximizes the difference between DC and fast capacitive division. Two original feedback "
                "resistor/gain-cap corners. Unspecified stray capacitance, leakage and contact injection stay open.",
        physical_fault="Prescribed-pin tests impose the historical endpoints and establish voltage only. Resistive "
        "tests precharge the feed terminal at 320 V using a test-fixture switch which opens at the onset. A 340 V Thevenin "
        "drive remains through the CB-372 nominal 1360 ohm feed, a 0.1 ohm final "
        "short, and positive conductance ramp from 1 nS to 10 S in 8 us. Source regulator, inductance, contacts, "
        "nonlinear ESR and fault interruption are unmodeled. Negative supply remains energized via the ideal scaled "
        "CB-373 source. Predicted current/energy are conditional; active device faults and destruction are unmodeled.",
        audio_scope="Faults begin with a silent charged circuit, criterion 0.700 V receiver change. Separate playing controls use "
                    "a 1.35 V peak pedal tone, six 24-cycle runs, 301.650381 V upstream, archival +/− feedback corners. "
                    "Nominal midpoint reference. Stored spectral results use the last three cycles. A real switch, live-note "
                    "fault, energization, selection and fault clearing need separate verification.",
        rail_diode_scope="Four comparable replays add a US1G directly across the supply pins with anode to PA− and cathode to PA+. "
                         "All compensated midpoint references already connect directly to the two actual PA pins.",
        implementation="Add one blocking diode and one high-voltage storage capacitor; replace two reference capacitors "
                       "and specify the divider ratio. Existing four ideal contacts still require an isolated drive and "
                       "real HV devices. At 320 V, 1 uF stores 51.2 mJ. CB-372 loaded floor 301.650381 V leaves 1.650381 V "
                       "above 300 V before diode drop; full feed/regulator/tolerance rerun remains outstanding.",
        source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in input_files},
        model_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in models}, controls=controls, audio=tones, rows=rows)
    target=SIM/"return-direct-isolation.json"
    target.with_suffix(".partial").write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    target.with_suffix(".partial").replace(target)


if __name__ == "__main__":
    main()
