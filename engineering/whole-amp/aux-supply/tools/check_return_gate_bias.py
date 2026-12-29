"""Check prospective LT8300 magnetics and local mute-gate voltage at the CB-403 interface."""
from hashlib import sha256
from itertools import product
import json
from math import atan, sqrt
from pathlib import Path

import numpy as np
from check_return_driver_feed import RESULTS
from screen_envelope import spice

SOURCES = {
    "controller": "https://www.analog.com/media/en/technical-documentation/data-sheets/lt8300.pdf",
    "2:1 winding": "https://www.we-online.com/components/products/datasheet/750311660.pdf",
    "1:1 winding": "https://www.we-online.com/components/products/datasheet/750312559.pdf",
    "rectifier": "https://www.st.com/resource/en/datasheet/stps1h100.pdf",
    "shunt": "https://www.onsemi.com/pdf/datasheet/uj3n065080k3s-d.pdf",
}
# The ratio and feedback resistor windows are application allowances. Wuerth
# gives nominal turns ratios only. A sampled diode drop is assumed, not rated.
RATIO_ERROR = .01
RESISTOR_ERROR = .002
VF = (.15, .85)
IFB = (98e-6, 102e-6)
IPEAK_MIN = (.034, .070)
IPEAK_MAX = .292
PLAY_TARGET = 18.
GATE_ABS = 20.
PRELOAD = 33e3
OUTPUT_LOAD = .0025
RAW_MAX = 30.


def first_packet(part, n, inductance, current, start, vf, cap, step):
    # Refer the magnetizing inductance and switch current to the secondary.
    # The LC loop is valid up to first current zero. Subsequent oscillation is discarded.
    secondary_L, secondary_I = inductance/n**2, n*current
    initial = start + vf
    time_constant = sqrt(secondary_L*cap)
    tzero = time_constant * atan(secondary_I*sqrt(secondary_L/cap)/initial)
    peak = sqrt(initial**2 + inductance*current**2/cap) - vf
    deck = f"""First free secondary current pulse, {part}
Lsec 0 sense {secondary_L:.14g} ic={secondary_I:.14g}
Vdrop sense out {vf:.14g}
Cout out 0 {cap:.14g} ic={start:.14g}
.options reltol=1e-9 abstol=1e-13 vntol=1e-10
.save v(out) i(Lsec)
.end
"""
    spice.load(deck)
    try:
        spice.cmd(f"tran {step:.12g} {1.25*tzero:.12g} 0 {step:.12g} uic")
        t, v, i = (np.array(spice.vector(name)) for name in ("time","v(out)","i(lsec)"))
        assert t[-1] >= tzero*1.249
        k = int(np.flatnonzero(i <= 0)[0])
        observed_t = float(np.interp(0.,i[k-1:k+1][::-1],t[k-1:k+1][::-1]))
        observed_V = float(np.interp(observed_t,t,v))
    finally:
        spice.cmd("destroy all")
        spice.cmd("remcirc")
    assert abs(observed_t-tzero)<1e-9 and abs(observed_V-peak)<1e-4
    return dict(max_step_ns=step*1e9, initial_V=start, diode_V=vf, cap_F=cap, primary_L_H=inductance,
                primary_peak_A=current, formula_t_ns=tzero*1e9, transient_t_ns=observed_t*1e9,
                formula_peak_V=peak, transient_peak_V=observed_V, deck_sha256=sha256(deck.encode()).hexdigest())


def compare(part, turns, primary_L, leakage_max, input_W):
    feedback = turns*(PLAY_TARGET+.5)/100e-6
    rows=[]
    for i,r,n,vf in product(IFB, (feedback*(1-RESISTOR_ERROR),feedback*(1+RESISTOR_ERROR)),
                             (turns*(1-RATIO_ERROR),turns*(1+RATIO_ERROR)),VF):
        reflected = i*r
        v = reflected/n-vf
        rows.append(dict(feedback_A=i, resistor_ohm=r, turns=n, sample_diode_V=vf, output_V=v,
                         reflected_V=reflected, diode_reverse_V=v+RAW_MAX/n))
    low=min(r["output_V"] for r in rows)
    high=max(r["output_V"] for r in rows)
    max_reflected=max(r["reflected_V"] for r in rows)
    lmin,lmax=.9*primary_L,1.1*primary_L
    # Use the controller's specified 34 mA low limit at the short-time corner.
    t_sample=lmin*IPEAK_MIN[0]/max_reflected
    t_on=lmin*IPEAK_MIN[0]/RAW_MAX
    min_load=lmax*IPEAK_MIN[1]**2*9000/(2*low)
    preload_low=low/(PRELOAD*1.01)
    max_out_W=high*(OUTPUT_LOAD+high/(PRELOAD*.99))
    # Use a finite output reservoir at the same corner to cross-check the
    # constant-output approximation for the 350 ns sampling criterion.
    timed=max(rows,key=lambda r:r["reflected_V"])
    sample=[first_packet(part,timed["turns"],lmin,IPEAK_MIN[0],timed["output_V"],
                         timed["sample_diode_V"],2.2e-6,step) for step in (2e-9,1e-9)]
    packets=[]
    for cap in (2.2e-6,4.7e-6):
        v=high
        for number in range(1,9):
            one=first_packet(part,turns,lmax,IPEAK_MAX,v,0.,cap,2e-9)
            v=one["formula_peak_V"]
            packets.append(dict(number=number,under_gate_absolute=v<GATE_ABS,**one))
    return dict(part=part, nominal_ratio=turns, nominal_L_H=primary_L, max_leakage_H=leakage_max,
                RFB_ohm=feedback, voltage_corners=rows, output_range_V=[low,high],
                minimum_on_ns=t_on*1e9, minimum_demagnetization_ns=t_sample*1e9,
                sample_transients=sample, sampling_time_pass=all(r["transient_t_ns"]>=350 for r in sample),
                minimum_on_time_pass=t_on>=160e-9, preload_required_A=min_load, preload_available_min_A=preload_low,
                preload_pass=preload_low >= min_load, preload_max_W=high**2/(.99*PRELOAD),
                max_load_and_preload_W=max_out_W, end_to_end_efficiency_required=max_out_W/input_W,
                ideal_switch_max_V=RAW_MAX+max_reflected, ideal_rectifier_reverse_max_V=max(r["diode_reverse_V"] for r in rows),
                peak_secondary_normal_A=turns*(1+RATIO_ERROR)*IPEAK_MAX,
                max_leakage_energy_normal_J=.5*leakage_max*IPEAK_MAX**2, unloaded_pulse_sensitivity=packets)


def main():
    baseline=RESULTS/"return-protection-margin.json"
    prior=json.loads(baseline.read_text())
    assert prior["summaries"]["allocated"]["passed"]==72
    power=max(prior["raw_gate_power_trials_W_each"])
    trials=[compare("750311660",2,350e-6,4.5e-6,power),compare("750312559",1,300e-6,4e-6,power)]
    out=dict(checkpoint="CB-405",hardware_verified=False,sources=SOURCES,inputs_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (baseline, Path(__file__))},
             assumptions=dict(raw_supply_V=[16.,RAW_MAX], raw_input_W_each=power, ratio_error_fraction=RATIO_ERROR,
                              installed_resistor_error_fraction=RESISTOR_ERROR, sampled_diode_V=VF, active_local_A=OUTPUT_LOAD,
                              preload_ohm=PRELOAD, preload_tolerance_fraction=.01, minimum_load_frequency_Hz=9000,
                              effective_output_cap_F=[2.2e-6,4.7e-6], shunt_absolute_negative_magnitude_V=GATE_ABS),
             scope="Primary-side regulation calculation and lossless isolated pulse cross-check. Absolute gate limit assumes a rail-to-rail PLAY output. Leakage ringing, load regulation, actual gate offset, switching packet count, rail supervision and input efficiency require characterization.",
             trials=trials)
    (RESULTS/"return-gate-bias.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    for t in trials:
        print(t["part"], "bias V",t["output_range_V"],"sampling ns",t["sample_transients"][-1]["transient_t_ns"],
              "on ns",t["minimum_on_ns"], "preload mA",1000*t["preload_required_A"],1000*t["preload_available_min_A"],
              "reverse V",t["ideal_rectifier_reverse_max_V"],"efficiency",t["end_to_end_efficiency_required"],flush=True)


if __name__=="__main__":
    main()
