"""CB-449. Follow the direct-return PA rails until the local reserves run down."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

import check_return_direct_isolation as original


def protected(deck, design, capacitance_uF, reset_ohm):
    """Use the CB-444 local rail pins. Include a DC load on every new capacitor."""
    parts = []
    if design in ("lower", "dual", "dual_reset"):
        parts.extend(["R449chargeN neg15 nchg449 47", "D449chargeN nstore449 nchg449 DI_US1G",
                      f"C449reserveN nstore449 0 {capacitance_uF}u", "R449dividerN nstore449 nref449 1000",
                      "R449dividerG nref449 0 470", "V449sink local_neg nsink449 0",
                      "D449sink nsink449 nref449 DI_US1G"])
    if design in ("upper", "dual", "dual_reset"):
        parts.extend(["R449chargeP pos15 pchg449 47", "D449chargeP pchg449 pstore449 DI_US1G",
                      f"C449reserveP pstore449 0 {capacitance_uF}u", "R449bleed pstore449 0 4700",
                      "R449limit pstore449 fsrc449 47", "V449floor fsrc449 fdiode449 0",
                      "D449floor fdiode449 chiprail8 DI_US1G"])
    if design == "feed_shunts":
        parts.extend(["V449l local_neg lsh449 0","R449l lsh449 local_source .33",
                      "V449h chiprail8 hsh449 0","R449h hsh449 supply 2"])
    if design == "dual_reset":
        # The performance bound assumes the sensing and gate drive remain available at low voltage.
        parts.extend(["B449command resetcmd449 0 V=min(1,max(0,(2.5-v(chiprail8,local_neg))/.2))*"
                      "min(1,max(0,(1-abs(v(pos15)))/.2))*min(1,max(0,(1-abs(v(neg15)))/.2))",
                      "R449response resetcmd449 enable449 1000", "C449response enable449 0 100n",
                      f"B449high chiprail8 resetH449 I=v(chiprail8,resetH449)*(1p+v(enable449)/{reset_ohm})",
                      "V449h resetH449 0 0",
                      f"B449low local_neg resetL449 I=v(local_neg,resetL449)*(1p+v(enable449)/{reset_ohm})",
                      "V449l resetL449 0 0"])
    return original.CHANGE(deck, ".end", "\n".join([*parts, ".end"])) if parts else deck


def ramp(before, start, duration):
    return f"PWL(0 {before} {start:.9f} {before} {start+duration:.9f} 0)"


def operating_deck(models, job):
    kind = job["fault"]
    site = "shared_both" if kind == "all_local_feeds" else kind
    d = original.build(models, site, "midrail", 1, 0)
    us = job["fall_us"] * 1e-6
    offset = job["aux_lag_ms"] * .001
    hv_start = original.CONTACT_DATE + max(0, -offset)
    aux_start = original.CONTACT_DATE + max(0, offset)
    fall = "PWL(0 320 1m 320 0.001008000 0)"
    if job["fault"].startswith("shared") or kind == "all_local_feeds":
        if us != 8e-6 or hv_start != original.CONTACT_DATE:
            d = original.CHANGE(d, "VREC supply 0 "+fall, "VREC supply 0 "+ramp(320,hv_start,us))
    if kind == "all_local_feeds":
        d = original.CHANGE(d, "VLV pos15 0 15", "VLV pos15 0 "+ramp(15,aux_start,us))
        d = original.CHANGE(d, "VNEG neg15 0 PWL(0 -15 1m -15 0.001008000 0)",
                            "VNEG neg15 0 "+ramp(-15,aux_start,us))
    return protected(d, job["design"], job["cap_uF"], job["reset_ohm"])


def calculate_fault(models, job):
    deck = operating_deck(models, job)
    design = job["design"]
    voltage = ["chiprail8", "local_neg", "plus", "minus", "fx_return", "reservoir", "hold_cap",
               "cap_internal", "preout", "pos15", "neg15", "cmd13", "island13"]
    if job["fault"] in original.LOCAL:
        voltage.remove("hold_cap")
    branches = {}
    if design in ("lower","dual","dual_reset"):
        voltage += ["nstore449","nref449","nsink449"]
        branches["lower_sink"] = ("v449sink#branch","local_neg","nref449")
    if design in ("upper","dual","dual_reset"):
        voltage += ["pstore449","fdiode449"]
        branches["upper_floor"] = ("v449floor#branch","pstore449","chiprail8")
    if design == "feed_shunts":
        voltage += ["local_source","supply"]
        branches.update(upper_bypass=("v449h#branch","chiprail8","supply"),lower_bypass=("v449l#branch","local_neg","local_source"))
    if design == "dual_reset":
        voltage += ["enable449"]
        branches.update(upper_reset=("v449h#branch","chiprail8",None), lower_reset=("v449l#branch","local_neg",None))
    sp = original.tracking.pa.pedal.gain.sp
    attempts=[]
    for label, extra_option in (("archive",""), ("tight",".options reltol=0.0001"),
                                ("charge",".options reltol=0.0001 chgtol=0.1p")):
        used = original.CHANGE(deck,".end",extra_option+"\n.end") if extra_option else deck
        sp.load(used)
        sp.cmd("save " + " ".join([*(f"v({s})" for s in voltage), *(s[0] for s in branches.values())]))
        sp.cmd(f"tran 1u {job['stop_s']} 0 {job['step_us']}u")
        time=np.array(sp.vector("time"))
        finish=float(time[-1])
        attempts.append(dict(solver=label,end_s=finish,deck_sha256=sha256(used.encode()).hexdigest()))
        if finish >= job["stop_s"]*(1-1e-9) and np.all(np.diff(time)>0):
            break
        sp.cmd("destroy all")
    else:
        return dict(**job,complete=False,attempts=attempts,deck_sha256=sha256(deck.encode()).hexdigest())
    v = {n: np.array(sp.vector("v("+n+")")) for n in voltage}
    assert all(np.isfinite(w).all() for w in v.values())
    hi,lo,p,m=(v[n] for n in ("chiprail8","local_neg","plus","minus"))
    span = hi-lo
    lower = np.minimum(p,m)-lo
    upper = hi-np.maximum(p,m)
    cm = (p+m)/2
    after = time >= original.CONTACT_DATE
    def first(flags):
        indices = np.flatnonzero(flags & after)
        return float(time[indices[0]]-original.CONTACT_DATE) if len(indices) else None
    def sampled(n):
        return {str(s):round(float(np.interp(s,time,v[n])),9)
                for s in (0,.008,.175,.5,1,2,5) if s<=job["stop_s"]}
    currents = {}
    for name,(node,a,b) in branches.items():
        current = np.array(sp.vector(node))
        drop = v[a] if b is None else v[a]-v[b]
        curr = current[after]
        currents[name] = dict(initial_mA=float(1000*current[0]),signed_range_mA=[float(1000*curr.min()),float(1000*curr.max())],
                              post_fault_charge_mC=float(1000*np.trapezoid(curr,time[after])),
                              post_fault_dissipation_mJ=float(1000*np.trapezoid(curr*drop[after],time[after])))
    storage = {"reservoir":80.}
    if "hold_cap" in v:
        storage["hold_cap"] = 1.
    for name in ("nstore449","pstore449"):
        if name in v:
            storage[name]=job["cap_uF"]
    charge = {name:dict(cap_uF=cap, terminal_V=sampled(name),
                        initial_mJ=float(.0005*cap*v[name][0]**2), final_mJ=float(.0005*cap*v[name][-1]**2))
              for name,cap in storage.items()}
    row = dict(**job,complete=True,attempts=attempts,deck_sha256=sha256(deck.encode()).hexdigest(),samples=len(time),end_s=float(time[-1]),
               span_range_V=[float(span.min()),float(span.max())], first_reverse_span_s_after_loss=first(span<0),
               first_individual_input_outside_s_after_loss=first((lower<0)|(upper<0)),
               operating_window_departure_s_after_loss=first((cm-lo<12)|(hi-cm<12)|(span<20)),
               smallest_individual_margin_V=[float(lower.min()),float(upper.min())],
               smallest_common_mode_margin_V=[float((cm-lo).min()),float((hi-cm).min())],
               maximum_differential_V=float(np.max(abs(p-m))),
               peak_receiver_departure_V=float(np.max(abs(v["fx_return"]-v["fx_return"][0]))),
               node_samples_V={s:sampled(s) for s in ("chiprail8","local_neg","plus","minus","cap_internal","preout")},
               storage=charge,branches=currents)
    def worst_at(mask):
        indices = np.flatnonzero(mask)
        index = indices[np.argmin(np.minimum(lower,upper)[indices])]
        return dict(after_loss_s=float(time[index]-original.CONTACT_DATE),span_V=float(span[index]),
                    lower_pin_V=float(lo[index]),upper_pin_V=float(hi[index]),plus_input_V=float(p[index]),
                    minus_input_V=float(m[index]),closest_individual_margin_V=float(min(lower[index],upper[index])),
                    common_mode_margin_V=float(min(cm[index]-lo[index],hi[index]-cm[index])))
    row["closest_pin_events"] = {key:worst_at(mask) for key,mask in
                                (("all_times",after),("span_at_least_20_V",after & (span>=20)),
                                 ("span_at_least_24_V",after & (span>=24)),
                                 ("playing_before_mute", after & (v["cmd13"]-v["island13"] < -10.05))) if np.any(mask)}
    if design == "dual_reset":
        row["reset_condition_first_true_s_after_loss"] = first(v["enable449"]>.1)
    if "nstore449" in v:
        row["loaded_negative_auxiliary_extra_mA"] = float(1000*(v["nstore449"][0]-v["nref449"][0])/-1000)
    if "pstore449" in v:
        row["loaded_positive_auxiliary_extra_mA"] = float((v["pstore449"][0]/4700)*1000+currents["upper_floor"]["initial_mA"])
    sp.cmd("destroy all")
    return row


def audio(models, design, hz, sign):
    reference = original.reference_network
    def changed(deck, *args):
        return protected(reference(deck, *args), design, 470, .25)
    with patch.object(original,"reference_network",changed):
        row=original.audio_case((models,hz,sign))
    row["design"] = design
    return row


def run_job(args):
    models,job=args
    if job["type"]=="audio":
        return audio(models,job["design"],job["Hz"],job["sign"])
    return calculate_fault(models,job)


def main(models,cache):
    source=original.SIM/"return-direct-isolation.json"
    old=json.loads(source.read_text())
    jobs=[]
    def add(design, fault="all_local_feeds", fall=8, lag=0, cap=470, stop=5, step=50, reset=.25):
        jobs.append(dict(type="fault",design=design,fault=fault,fall_us=fall,aux_lag_ms=lag,cap_uF=cap,stop_s=stop,step_us=step,reset_ohm=reset))
    add("control","shared_both",stop=.175,step=1)
    add("control","shared",stop=.175,step=1)
    add("control");add("feed_shunts");add("lower",cap=1000);add("upper");add("dual");add("dual_reset")
    add("dual_reset",step=20);add("dual_reset",reset=2)
    add("dual_reset",fall=8,lag=-10,cap=376);add("dual_reset",fall=1,lag=-10,cap=376);add("dual_reset",fall=1000,lag=10,cap=564)
    add("dual_reset","shared",stop=.175,step=5);add("dual_reset","shared_both",stop=.175,step=5)
    add("dual_reset","pin_to_reserve",stop=.008,step=.125)
    jobs += [dict(type="audio",design=d,Hz=hz,sign=s) for d in ("control","dual_reset") for hz in (20,1000,20000) for s in (-1,1)]
    assert len(jobs)==28
    cache.mkdir(parents=True,exist_ok=True)
    inputs=[Path(__file__),Path(original.__file__),source,*models]
    signature=b"".join(sha256(f.read_bytes()).digest() for f in inputs)
    rows=[]
    with ProcessPoolExecutor(max_workers=4,max_tasks_per_child=1) as pool:
        todo={}
        for j in jobs:
            p=cache/(sha256(signature+json.dumps(j,sort_keys=True).encode()).hexdigest()+".json")
            if p.exists():
                rows.append(json.loads(p.read_text()))
            else:
                todo[pool.submit(run_job,(models,j))]=p
        for f in as_completed(todo):
            p=todo[f]
            r=f.result()
            rows.append(r)
            tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(r,allow_nan=False));tmp.replace(p)
            print(r["design"],r.get("fault",r.get("frequency_Hz")),r.get("span_range_V",r.get("gain_error_dB")),flush=True)
    faults=[r for r in rows if "fault" in r]
    audio_rows=[r for r in rows if "frequency_Hz" in r]
    for r in faults:
        if r["design"]=="control" and r["fault"] in ("shared","shared_both"):
            historic,=[x for x in old["rows"] if x["fault"]==r["fault"] and x["stop_ms"]==175 and not x["reverse_supply_diode"]]
            assert historic["deck_sha256"]==r["deck_sha256"] and abs(historic["span_V"][0]-r["span_range_V"][0])<1e-5
    for r in audio_rows:
        assert r["complete"]
        if r["design"]=="control":
            h,=[a for a in old["audio"] if (a["frequency_Hz"],a["corner_sign"])==(r["frequency_Hz"],r["corner_sign"])]
            assert r["deck_sha256"]==h["deck_sha256"] and abs(r["gain_error_dB"]-h["gain_error_dB"])<.0001
    record=dict(checkpoint="CB-449",complete=all(r["complete"] for r in rows),
        completed_case_count=sum(r["complete"] for r in rows),requested_case_count=len(jobs),hardware_verified=False,layout_adopted=False,
        references={"PA340":"https://www.apexanalog.com/resources/products/pa340u.pdf",
                    "rectifier":"Diodes Incorporated US1G 400 V manufacturer model, same hash as CB-444"},
        published_limits="PA340 Rev D pp.4–6: common mode between actual powered rails, ±16 V differential, 350 V maximum total span. Operating CM sits 12 V inside each rail. Minimum recommended span 20 V.",
        topology="CB-444 1 uF PA+ storage, protected input transfer, compensated 1:1 divider, 80 uF PA− storage. New lower sink: −15 V / 47 ohm / US1G / reservoir to ground; 1 kohm + 470 ohm from reserve to ground; additional US1G drains local PA− into divider. Optional upper floor: +15 V / 47 ohm / US1G / reservoir to ground; 4.7 kohm bleeder, 47 ohm + US1G from reservoir to PA+. All model initial conditions are charged, loaded normal equilibrium.",
        reset="Exploratory bilateral two-contact ground reset. Conductance starts increasing only with |V±15| below 1 V and PA rail span below 2.5 V. Full command is reached with both auxiliary magnitudes below 0.8 V and span below 2.3 V. A 100 us first-order driver limits contact conductance slew. Ideal comparator and maintained drive, 0.25 or 2 ohm on, 1 Tohm off. Implementation and energy to operate the supervisory switch at blackout are unqualified.",
        fixture="All-local-feeds drops +320 V and both ±15 V. CB-444 shared_both drops +320 V and −15 V but leaves +15 V powered. Shared drops +320 V with both auxiliaries alive. +/-10 ms offsets begin mute at the first loss, with the original 1.369 us delay. The rest of the loaded circuit retains independent tube and park references. Hard pin-to-reserve is a prescribed PA-pin voltage and a separate contained-fault diagnostic.",
        interpretation="PA340 macromodel includes I1 3 4 1.13E−3, an independent positive-to-negative quiescent source even at zero applied supply. Other internal sources also persist. Below the minimum supply span these numerical voltages flag unresolved rail ordering; the manufacturer supplies no sub-minimum current law or silicon damage prediction.",
        metrology="Node samples use seconds from simulation start; event times use seconds since first supply loss at t=1 ms. Positive currents run from PA− into the negative divider, from positive storage/47 ohm into PA+, and from each PA pin to ground through the optional reset. Upper-floor dissipation includes its 47 ohm limiter and diode. Reservoir currents and charges are circuit predictions at 85 °C; auxiliary brownout profile, inrush, leakage, contact drive, regulator thermal behavior and silicon decay require separate checks.",
        input_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in inputs},
        faults=sorted(faults,key=lambda r:(r["fault"],r["design"],r["fall_us"],r["step_us"],r["reset_ohm"])),
        audio=sorted(audio_rows,key=lambda r:(r["design"],r["frequency_Hz"],r["corner_sign"])))
    target=original.SIM/"return-rail-sequence.json"
    tmp=target.with_suffix(".partial");tmp.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n");tmp.replace(target)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=4,type=Path)
    parser.add_argument("--cache",required=True,type=Path)
    args=parser.parse_args()
    main(tuple(args.models),args.cache)
