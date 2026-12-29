"""CB-435. R40 turn-on and separate rectifier faults at both mains settings."""
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import sys

import numpy as np

MODULE = Path(__file__).resolve().parents[1]
ROOT = MODULE.parents[3]
AMP_TOOLS = ROOT / "engineering/whole-amp/tools"
sys.path.insert(0, str(AMP_TOOLS))
import spice_runtime as sp
from check_main_winding_supply import WINDINGS
from check_bias_shunt import shunt

RESULT = MODULE / "runs/r40-pulse.json"
RESISTANCE = 900.0  # Installed lower screen, including tolerance, heat and drift.
FAULT_S = .4
END_S = .64
SOURCE_TOL = .02
NOMINAL_BIAS = WINDINGS["372JX"].bias_noload_V


def make_deck(nominal, line, phase, capacitance, fault):
    hz = 60 if nominal == 120 else 50
    peak = math.sqrt(2) * NOMINAL_BIAS * line * (1 + SOURCE_TOL)
    deck = f"""R40 stress from the 372JX no-load tap
.options method=gear reltol=0.0001 abstol=1e-10
Vtap tap 0 SIN(0 {peak:.12g} {hz} 0 0 {phase})
R40 tap k {RESISTANCE}
D7 raw k rect
.model rect D(Is=5n Rs=.05 N=1.8 Bv=1000 Ibv=5u Cjo=15p Tt=2u)
C28 raw 0 {capacitance}u IC=0
R39 raw bias_filter 4465
C27 bias_filter 0 10u
R38 bias_filter bias 20900
Rtrim bias stop 21k
R503 stop 0 31350
Ileak1 0 raw 65u
Ileak2 0 bias_filter 65u
.end
"""
    deck = shunt(deck, 2, 27).replace("C27 bias_filter 0 10u", f"C27 bias_filter 0 {capacitance}u IC=0")
    if fault != "healthy":
        terminals = {"D7 short": "raw k", "C28 short": "raw 0"}[fault]
        switch = (f"Vfault trigger 0 PWL(0 0 {FAULT_S} 0 {FAULT_S + 1e-6} 1)\n"
                  f"Sfault {terminals} trigger 0 faultmodel\n"
                  ".model faultmodel SW(Ron=.1 Roff=1e12 Vt=.5 Vh=0)\n")
        deck = deck.replace(".end\n", switch + ".end\n")
    return deck, hz, peak


def solve(nominal, line, phase, capacitance, fault, step_us):
    deck, hz, peak = make_deck(nominal, line, phase, capacitance, fault)
    sp.load(deck)
    sp.cmd("save time v(tap) v(k) v(raw) v(bias)")
    sp.cmd(f"tran {step_us}u {END_S} 0 {step_us}u uic")
    t, tap, k, raw, bias = (np.asarray(sp.vector(v)) for v in ("time", "v(tap)", "v(k)", "v(raw)", "v(bias)"))
    assert t[-1] >= END_S-1e-9 and np.all(np.diff(t)>0)
    power = (tap-k)**2 / RESISTANCE

    def energy(start, stop):
        inside = (t>start)&(t<stop)
        bounds = np.r_[start, t[inside], stop]
        return float(np.trapezoid(np.interp(bounds,t,power),bounds))

    event = 0 if fault == "healthy" else FAULT_S
    window = (t>=event)&(t<event+.1)
    index = np.flatnonzero(window)[np.argmax(power[window])]
    # Use five whole cycles for both line frequencies.
    mean = energy(END_S-5/hz, END_S)*hz/5
    hot_limit = 10 * (275 - 100) / (275 - 70)
    above = t[(t >= event) & (power > hot_limit)]
    out = dict(last_above_8p5366W_ms=float((above[-1]-event)*1000) if len(above) else 0.,
               final_five_cycle_peak_W=float(np.max(power[t >= END_S-5/hz])),primary_V=nominal, mains_V=nominal*line, Hz=hz, phase_deg=phase,
               each_cap_uF=capacitance, fault=fault, step_us=step_us,
               tap_peak_V=peak, peak_W=float(power[index]), peak_diff_V=float(abs(tap[index]-k[index])),
               time_to_peak_ms=float((t[index]-event)*1000), first100ms_J=energy(event,event+.1),
               settled_mean_W=mean, raw_before_fault_V=float(np.interp(FAULT_S-2e-6,t,raw)),
               bias_end_V=float(bias[-1]), samples=len(t), deck_sha256=hashlib.sha256(deck.encode()).hexdigest())
    grid = np.linspace(event,event+.06,601)
    trace = dict(t_ms=((grid-event)*1000).tolist(), power_W=np.interp(grid,t,power).tolist())
    sp.cmd("destroy all")
    return out, trace


def main():
    jobs = [(n,line,phase,cap,"healthy") for n,line,phase,cap in
            product((120,220),(.9,1.,1.1),(0,90,180,270),(8,12))]
    jobs.extend((n,1.1,phase,cap,fault) for n,phase,cap,fault in
                product((120,220),(0,90,180,270),(8,12),("D7 short","C28 short")))
    rows = [solve(*job,40)[0] for job in jobs]
    control = {}
    checks = []
    for fault in ("healthy","D7 short","C28 short"):
        subset=[i for i,r in enumerate(rows) if r["fault"]==fault]
        for metric in ("peak_W","first100ms_J","settled_mean_W"):
            i=max(subset, key=lambda i:rows[i][metric])
            fine,trace=solve(*jobs[i],10)
            tol={"peak_W":.03, "first100ms_J":.00035, "settled_mean_W":.002}[metric]
            diff=abs(rows[i][metric]-fine[metric])
            assert diff < tol,(jobs[i],metric,diff)
            checks.append(dict(fault=fault,metric=metric,index=i,coarse=rows[i][metric],fine=fine[metric],difference=diff,allowed=tol))
            if metric=="peak_W":control[fault]=dict(row=fine,trace=trace)

    peak = NOMINAL_BIAS * 1.02 * 1.1 * math.sqrt(2)
    bounds=dict(high_line_tap_pk_V=peak, half_wave_short_mean_W=peak**2/(4*RESISTANCE),
                full_wave_grounded_mean_W=peak**2/(2*RESISTANCE),
                startup_peak_W=peak**2/RESISTANCE, charged_diode_short_pk_V=2*peak,
                charged_diode_short_pk_W=4*peak**2/RESISTANCE)
    assert max(r["peak_W"] for r in rows if r["fault"]=="healthy") <= bounds["startup_peak_W"]+.001
    for r in rows:
        if r["fault"]=="C28 short":
            assert .95*bounds["half_wave_short_mean_W"] < r["settled_mean_W"] < bounds["half_wave_short_mean_W"]
        if r["fault"]=="D7 short":
            assert r["peak_W"]<bounds["charged_diode_short_pk_W"] and r["settled_mean_W"]<bounds["full_wave_grounded_mean_W"]
    sources=[Path(__file__),AMP_TOOLS/"check_main_winding_supply.py",AMP_TOOLS/"check_bias_shunt.py",AMP_TOOLS/"spice_runtime.py",MODULE/"runs/results.json"]
    result=dict(checkpoint="CB-435", measured_hardware=False,resistance_floor_ohm=RESISTANCE,
                source_tol=SOURCE_TOL, bounds=bounds,cases=rows, cross_checks=checks,limiting_traces=control,
                earlier_source_peak_V=json.loads((MODULE/"runs/results.json").read_text())["metadata"]["source_peak_V"],
                sources_sha256={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
                sources=["https://www.hammfg.com/files/parts/pdf/372JX.pdf","https://www.vishay.com/docs/28729/pr010203.pdf","https://www.te.com/en/product-7-2176614-3.html"],
                scope="Stiff sinusoidal bias source at factory upper no-load tolerance. Scaling the factory 120 V / 60 Hz ratio to the 220 V / 50 Hz setting is an assumption. Equal C27/C28 endpoints, two 27 V CB-225 shunt elements, 21 kΩ trim, 65 µA leakage per capacitor. Ground-referenced bias subcircuit only. A D7 short occurs after capacitors charge. Normal restart bound assumes a nonpositive raw capacitor voltage and a functioning diode. No fault clearance assumed.")
    RESULT.write_text(json.dumps(result,indent=1,allow_nan=False)+"\n")
    print(len(rows),"cases",len(checks),"refinements",bounds)
    print([(r["fault"],r["metric"],r["fine"]) for r in checks])


if __name__=="__main__":
    main()
