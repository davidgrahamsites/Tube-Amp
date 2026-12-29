"""Size the independent comparator, SCR gate and two supplies for the local screen dump."""
import json
import math
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]/'simulation'


def calculate():
    top, bottom = 4e6, 24900
    ratio_error = .0035
    gain_hi = 1 + top*(1+ratio_error)/(bottom*(1-ratio_error))
    gain_lo = 1 + top*(1-ratio_error)/(bottom*(1+ratio_error))
    # REF3425 supply/temperature allowance, TLV3201 offset, hysteresis and wiring allowance.
    vref_error = .003
    offset = .010
    leak = 50e-9 * top*(1+ratio_error)
    early = (2.5*(1-vref_error)-offset)*gain_lo-leak
    late = (2.5*(1+vref_error)+offset)*gain_hi+leak
    # Allocate an extra 30 mV before timing. After six time constants an input
    # initially at zero is within 10 mV of a fixed 3.2 V level (monotone crossing).
    rth = top*bottom/(top+bottom)*(1+ratio_error)
    tau = rth*25e-12
    assert 3.2*math.exp(-6) < .010
    overdriven = late+.030*gain_hi
    comparator_s = 55e-9
    scr_path_s = 20e-6  # includes unqualified gate, propagation and SCR turn-on
    other_s = 2e-6
    delay = 6*tau + comparator_s + scr_path_s + other_s
    caps = []
    for cap in (100e-9,220e-9,330e-9):
        rise_tau = .95*2200/2*.9*cap
        pin = 500-(500-overdriven)*math.exp(-delay/rise_tau)+1.7+1
        total_deadline = rise_tau*math.log((500-overdriven)/(500-(450-1.7-1)))
        caps.append(dict(cap_F=cap,conditional_peak_V=pin,total_deadline_s=total_deadline,
                         time_remaining_s=total_deadline-delay))
    # 1 k gate-cathode resistor matches ST holding/latching test conditions.
    rail_lo,rail_hi=4.9,5.1
    gate_v=1.30   # cold gate-voltage sensitivity; ST gives 0.8 V at 25 C
    driver_drop=.35
    gate_lo=(rail_lo-driver_drop-gate_v)/(1330*1.01)-gate_v/(1000*.99)
    source_hi=rail_hi/(1330*.99)
    housekeeping_A=.00030  # Includes 95 uA reference, 65 uA comparator, LDO and allowance.
    total_A=source_hi+housekeeping_A
    rfeed=3*28700
    raw_min=(early-13)/(rfeed*1.01)
    raw_power=(500-10)**2/(rfeed*.99)
    clamp_power=13*(500-13)/(rfeed*.99)
    # Individual feed resistors see up to the largest tolerance split.
    feed_r=28700*1.01
    worst_resistor=(500-10)**2*feed_r/(feed_r+2*28700*.99)**2
    reserve=json.loads((SIM/'primary-clamp-delay.json').read_text())
    remaining=reserve['remaining_W']-24.92*total_A
    hold_s=4.7e-6*(10-.8-5.5)/total_A  # local raw-side capacitor before isolation diode
    result=dict(checkpoint='CB-300',hardware_verified=False,trip_window_V=[early,late],raw_for_timing_V=overdriven,
            rth_ohm=rth,input_cap_allowance_F=25e-12,sense_time_s=6*tau,comparator_s=comparator_s,
            scr_path_allocation_s=scr_path_s,other_delay_s=other_s,total_delay_s=delay,caps=caps,
            minimum_gate_A=gate_lo,maximum_output_A=source_hi,maximum_feed_A=total_A,
            minimum_raw_source_A=raw_min,maximum_raw_ballast_total_W=raw_power,maximum_each_ballast_W=worst_resistor,
            maximum_zener_W=clamp_power,conditional_hold_s=hold_s,remaining_24V_W=remaining,
            raw_ballast_ohm=rfeed,fallback_min_local_V=10,fallback_max_local_V=13)
    assert gate_lo > .001 and source_hi<.004 and raw_min>total_A and remaining>0
    assert all(c['time_remaining_s']>0 for c in caps)
    return result


if __name__ == "__main__":
    (SIM/'screen-guard-drive.json').write_text(json.dumps(calculate(),indent=2)+'\n')
