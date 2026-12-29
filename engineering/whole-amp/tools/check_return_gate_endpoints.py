"""Probe the actual shunt gate-to-source voltage at the prospective bias endpoints."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from check_return_bridge_pulse import SIM
from check_return_playing_fault import window
from check_return_playing_matrix import digest, store
from check_return_playing_shunts import fixture, gate_deck
from check_return_bridge_waveform import sp


def probe(deck, command, stop, bias, step):
    lines = deck.splitlines()
    replacements = 0
    for i,line in enumerate(lines):
        if line.startswith(("Vctl13 ", "Vctl13B20 ")):
            assert line.count(" -18 ") == 2
            if bias != 18.:
                lines[i] = line.replace(" -18 ", f" {-bias:.12f} ")
            replacements += 1
    assert replacements == 2
    text = "\n".join(lines) + ("\n" if deck.endswith("\n") else "")
    sp.load(text)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save v(fx_return) v(gate13) v(island13) v(gate13b20) v(island13b20)")
        sp.cmd(f"tran {step}n {stop:.12f}u 0 {step}n")
        t = np.array(sp.vector("time"))*1e6
        assert t[-1] >= stop - 1e-6
        gates = {}
        for tag in ("", "b20"):
            y=np.array(sp.vector("v(gate13"+tag+")"))-np.array(sp.vector("v(island13"+tag+")"))
            a,b=int(np.argmin(y)),int(np.argmax(y))
            gates[tag or "first"] = dict(min_V=float(y[a]), min_time_us=float(t[a]),
                                         max_V=float(y[b]), max_time_us=float(t[b]))
        _,y=window(t,np.array(sp.vector("v(fx_return)")),command+.1,stop)
        residual=float(np.max(np.abs(y)))
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    return dict(bias_magnitude_V=bias,max_step_ns=step,gate_source=gates,residual_peak_V=residual,
                completed_us=float(t[-1]),deck_sha256=sha256(text.encode()).hexdigest())


def main(sic,diode):
    supply=SIM.parent/"aux-supply/results/return-gate-bias.json"
    reference=SIM/"return-startup-receiver.json"
    cb401=json.loads(reference.read_text())
    candidate,=(row for row in json.loads(supply.read_text())["trials"] if row["part"]=="750312559")
    # Use the longer of the tied highest-residual CB-401 faults.
    worst=max(cb401["comparisons"],key=lambda r:(r["revised_peak_V"],r["width_us"]))
    case=(worst["phase_deg"],worst["polarity"],worst["width_us"])
    deck,command,stop=gate_deck(fixture(sic,diode),*case,50,cb401["command_shift_ns"])
    old,=(r for r in cb401["runs"] if (r["phase_deg"],r["polarity"],r["width_us"],r["step_ns"])==(*case,5))
    assert sha256(deck.encode()).hexdigest()==old["deck_sha256"]
    lo,hi=candidate["output_range_V"]
    rows={}
    with ProcessPoolExecutor(max_workers=2) as pool:
        fs={pool.submit(probe,deck,command,stop,b,s):(b,s) for b,s in ((18.,5),(lo,10),(hi,10),(lo,5),(hi,5))}
        for f in as_completed(fs):
            rows[fs[f]]=f.result()
            print(f"{len(rows)}/5 endpoint and control traces",flush=True)
    nominal=rows[18.,5]
    assert abs(nominal["residual_peak_V"]-worst["revised_peak_V"])<1e-4
    checks=[]
    for b in (lo,hi):
        a,fine=rows[b,10],rows[b,5]
        gate_delta=max(abs(a["gate_source"][k][m]-fine["gate_source"][k][m])
                       for k in fine["gate_source"] for m in ("min_V","max_V"))
        rx_delta=abs(a["residual_peak_V"]-fine["residual_peak_V"])
        def levels(r):
            return (all(g["min_V"] >= -20. and g["max_V"] <= 3. for g in r["gate_source"].values()),
                    r["residual_peak_V"] <= 1.)
        checks.append(dict(bias_V=b,gate_extrema_difference_V=gate_delta,residual_difference_V=rx_delta,
                           model_gate_within_limits=levels(fine)[0],receiver_within_limit=levels(fine)[1],
                           verified=levels(a)==levels(fine) and gate_delta<.05 and rx_delta<.01))
    paths=(sic,diode,supply,reference,Path(__file__),Path(__file__).with_name("check_return_playing_shunts.py"))
    out=dict(checkpoint="CB-406",hardware_verified=False,source_sha256={p.name:digest(p) for p in paths},phase_deg=case[0],
             polarity=case[1],width_us=case[2],command_us=command,stop_us=stop,checks=checks,
             runs=[rows[k] for k in sorted(rows)],
             scope="Both imposed supplies at the same fixed bias magnitude. Differential gate voltages at both modeled transistor pins over the entire run. Nominal winding, one positive-crest playing fault, 50 ns gate command. No converter dynamics, gate driver output-stage model, supply sequencing, independent mismatches or physical wiring.")
    store(SIM/"return-gate-endpoints.json",out)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
