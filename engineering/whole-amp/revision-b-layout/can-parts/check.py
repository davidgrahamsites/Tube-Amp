"""Read saved records and recalculate capacitor losses and body spacing in SI and mm."""
import argparse
import csv
import hashlib
import json
from math import dist, isclose, pi, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent
AMP = BOARD.parent
RESULT = HERE / "evidence.json"
REF = {
    "source": "revision-b-layout/can-parts/sources.json",
    "offer": "../component-selection/current-build/parallel-bank-offer.json",
    "positions": "revision-b-layout/evidence/b1-positions.csv",
    "parts": "revision-b-layout/evidence/power-source.json",
    "footprints": "revision-b-layout/capture/patterns.py",
    "geometry": "revision-b-layout/spread/evidence/power-geometry.json",
    "wave": "revision-b-layout/evidence/loss-drive-242-64.json",
    "target": "revision-b-layout/evidence/cans-spread-target-0.5-453-drive-64.json",
    "leak": "simulation/parallel-reservoir-start.json",
    "factory": "tools/check_mable_parallel_rating.py",
    "mapping": "revision-b-layout/heat/power_loss.py",
    "series": "revision-b-layout/heat/reservoir.py",
}


def read(key):
    return json.loads((AMP / REF[key]).read_bytes())


def digest(name):
    return hashlib.sha256((AMP / name).read_bytes()).hexdigest()


def close(x, y):
    if not isclose(x, y, rel_tol=1e-8, abs_tol=1e-11):
        raise ValueError((x, y))


def losses(part, target):
    wave = read("wave")
    assert (wave["line_V"], wave["profile"], wave["steps"]) == (242, "drive", 64)
    assert target["signal"] == "453-drive-64" and target["condition"] == "target"
    assert target["inputs"][REF["wave"]] == digest(REF["wave"])
    assert target["inputs"][REF["series"]] == digest(REF["series"])
    assert not target["hardware_verified"] and not target["release"]
    model = target["result"]
    cards = wave["windows"][-1]["cards"]
    cap, v = part["C_uF"], part["volts"]
    i5 = part["leakage_uA_factor_sqrt_uF_V"] * sqrt(cap*v) * 1e-6
    close(read("leak")["can_leakage_reference_A"], i5)
    rows = {}
    for j, name in enumerate(("C29", "C30")):
        c, r = cards[name], cards["Rleakcan" + "AB"[j]]
        assert c["nodes"] == r["nodes"] == ["b_main", "0"] and c["value"] == "56u"
        close(float(r["value"]), v / i5)
        irms = c["rms_A"]
        close(irms, model["mapped_A"][j])
        leak = c["rms_V"]**2 * i5 / v
        fixed = c["mean_V"] * i5
        close(r["mean_A"], c["mean_V"] * i5 / v)
        close(leak, r["mean_W"])
        close(leak, model["leakage_W"][j])
        series = irms**2 * 0.50
        close(series + leak, model["base_W"][j])
        rows[name] = dict(mean_V=c["mean_V"], rms_V=c["rms_V"], rms_A=irms, peak_A=c["peak_A"],
                          parallel_mean_uA=r["mean_A"]*1e6, parallel_W=leak, held_I5_W=fixed,
                          difference_W=fixed-leak, ripple_050_W=series,
                          parallel_total_W=series+leak, held_I5_total_W=series+fixed)
    assert rows["C29"] == rows["C30"]
    nearby = {}
    for ref, diode in (("D510","Dcatch"), ("D511","Dspare")):
        assert cards[diode]["value"] == "DI_US1M"
        nearby[ref] = dict(card=diode, model="DI_US1M", mean_W=cards[diode]["mean_W"])
    rate = part["ripple_A_120_Hz_105_C"]
    low = rate * part["ripple_k_50_60_Hz"]
    tab = []
    for m in (1-part["tol"], 1, 1+part["tol"]):
        u = cap*m
        r = part["tan_delta_max_120_Hz_20_C"] / (2*pi*120*u*1e-6)
        tab.append(dict(each_uF=u, bank_uF=2*u, equivalent_120_Hz_ohm=r,
                        single_R_trial_at_same_current_W=r*irms**2))
    return dict(nearby_trial=nearby, air_C=model["air_C"], I5_uA=i5*1e6, test_W=v*i5, Rp_ohm=v/i5, per_can=rows,
                bank_difference_W=sum(q["difference_W"] for q in rows.values()),
                drift_pct=100*(fixed/leak-1), capacitance_trials=tab, low_frequency_rating_A=low,
                fraction_of_120_Hz=irms/rate, fraction_of_50_Hz=irms/low,
                fixed_total_splits_A=[[2*irms*f, 2*irms*(1-f)] for f in (.5,.6,1.)])


def geometry(src, target):
    with (AMP / REF["positions"]).open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    bias = ("C27", "C28", "C440")
    cans = ("C29", "C30")
    assert sorted(p["ref"] for p in rows if p["package"].endswith(":NFA200_P7")) == list(bias)
    assert "NFA200VB10M8 formed lead trial" in (AMP / REF["footprints"]).read_text()
    selected = {p["ref"]: p for p in rows if p["board"] == "power"}
    pins = read("parts")["positions"]
    geom = read("geometry")
    assert target["pcb"] == geom["pcb_hash"]
    pads, ctr = {}, {}
    mxh, nfa = src["mxh"], src["bias"]
    for ref in cans + bias + ("D510", "D511"):
        key = src if ref in cans else nfa if ref in bias else src["diodes"]
        assert selected[ref]["mpn"] == key["mpn"]
        points = {p[0]: p for p in geom["parts"][ref]["pads"] if p[0]}
        first, second = points["1"], points["2"]
        assert {k:p[1] for k,p in points.items()} == pins[ref]["pins"]
        pitch = dist(first[2:4], second[2:4])
        if ref in cans + bias:
            assert [first[1], second[1]] == (["B_RAW","GND"] if ref in cans else
                    ["GND", {"C27":"BIAS_FILTER","C28":"BIAS_RAW","C440":"BIAS_STORE"}[ref]])
            close(pitch, mxh["pitch_mm"] if ref in cans else 7.)
            for p in points.values():
                assert p[7:9] == ([mxh["holes_mm"]]*2 if ref in cans else [1.,1.])
        ctr[ref] = [(a+b)/2 for a,b in zip(first[2:4], second[2:4])]
        pads[ref] = dict(pin_1=first[1:4], pin_2=second[1:4], pitch_mm=pitch, center_mm=ctr[ref])
    od = mxh["nominal_OD_mm"]+mxh["OD_tol_mm"]
    gaps = {"C29-C30": dist(ctr["C29"], ctr["C30"])-od,
            "C30-C28": dist(ctr["C30"], ctr["C28"])-(od+nfa["OD_max_mm"])/2}
    for c,d in (("C29","D511"),("C29","D510"),("C30","D510")):
        close(geom["parts"][d]["origin"][0], ctr[d][0])
        gaps[c+"-"+d] = abs(ctr[c][0]-ctr[d][0])-(od+src["diodes"]["body_OD_max_mm"])/2
    form = [(pads["C28"]["pitch_mm"]-nfa["pitch_mm"]+s*nfa["pitch_tol_mm"])/2 for s in (-1,0,1)]
    return dict(pcb_hash=geom["pcb_hash"], pad_data_mm=pads, centered_gap_mm=gaps,
                minimum_overhead_mm=mxh["nominal_length_mm"]+mxh["length_tol_mm"]+src["vent"]["min_clear_mm"],
                each_lead_out_mm=form, nominal_wire_clearance_per_side_mm=(1-nfa["lead_mm"])/2)


def build():
    src, target, offer = read("source"), read("target"), read("offer")
    observed = offer["supplier_observation"]
    assert offer["rows"][0]["part"] == src["mpn"]
    assert observed["ordering_code"] == src["sourcing"]["mouser_historical"]["code"]
    assert not observed["actual_checkout_or_delivery_quote"]
    close(round(2*observed["unit_price_at_1_CNY"],2), observed["subtotal_before_freight_CNY_for_2"])
    return dict(scope="Saved arithmetic only. No purchasing, fit or release approval.",
                source_sha256={name:digest(name) for name in REF.values()},
                price_date=offer["checked_local_date"], historical=observed,
                loss=losses(src["mxh"],target), fit=geometry(src,target))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if RESULT.read_text() != output:
            raise SystemExit("Recheck changed input records before rebuilding.")
    else:
        RESULT.write_text(output)
    print("Verified capacitor inputs, loss arithmetic and pad positions.")
