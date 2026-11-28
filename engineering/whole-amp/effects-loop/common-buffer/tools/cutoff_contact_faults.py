"""Resolve the disconnect and precharge contacts during the failed-through PA charge test."""
from itertools import product
import json
from math import exp, log

import numpy as np

from low_line_rail import sp
from output_thermal_budget import RESULTS, read
from rearm_discharge import BRANCHES

TRIP_V = 329.983
OPEN_S = .002
END_S = .5


def solve(voltage, raw, series, bleed_g, cap, duration):
    conductance = 1 / series + bleed_g
    final = raw / (series * conductance)
    tau = cap / conductance
    return final + (voltage - final) * exp(-duration / tau), final, tau


def trial(raw, main_welded, bypass_welded, with_bleeds, fixed, precharge, cap):
    bleed_g = sum(1 / (r * 1.05) for r in BRANCHES.values()) if with_bleeds else 0
    main_control = 'one' if main_welded else 'arm'
    bypass_control = 'one' if bypass_welded else 'arm'
    sp.load(f"""PA branch contact state during fault
Vraw raw 0 {raw}
Vone one 0 1
Varm arm 0 PWL(0 1 {OPEN_S} 1 {OPEN_S+1e-9} 0)
Sm raw feed {main_control} 0 contact
Rf feed pre {fixed}
Sp pre pa {bypass_control} 0 contact
Rpre pre pa {precharge}
.model contact SW(Ron=.001 Roff=1e12 Vt=.5 Vh=0)
Rb pa 0 {1/bleed_g if bleed_g else 1e12}
Cb pa 0 {cap} IC={TRIP_V}
.end""")
    sp.cmd('save v(pa) v(feed) v(pre) i(vraw)')
    sp.cmd(f'tran 25u {END_S} 0 25u uic')
    time, pa, feed, pre, source_i = (
        np.array(sp.vector(name)) for name in ('time','v(pa)','v(feed)','v(pre)','i(vraw)'))
    assert time[-1] >= END_S - 1e-9
    def at_10ms(vector):
        return float(np.interp(.01,time,vector))
    crossings = np.flatnonzero(pa >= 350)
    crossing = None
    if len(crossings):
        i = crossings[0]
        crossing = float(np.interp(350,pa[i-1:i+1],time[i-1:i+1]))
    first, _, _ = solve(TRIP_V,raw,fixed,bleed_g,cap,OPEN_S)
    if main_welded:
        resistance = fixed if bypass_welded else fixed + precharge
        expected, final, tau = solve(first,raw,resistance,bleed_g,cap,END_S-OPEN_S)
        predicted_crossing = OPEN_S + tau*log((final-first)/(final-350)) if final>350 else None
    else:
        expected = first*exp(-bleed_g*(END_S-OPEN_S)/cap)
        predicted_crossing = None
    assert abs(pa[-1]-expected)<.002
    assert (crossing is None)==(predicted_crossing is None)
    if crossing is not None:
        assert abs(crossing-predicted_crossing)<.000002
    sp.cmd('destroy all')
    return dict(raw_V=raw, main_welded=main_welded,bypass_welded=bypass_welded,bleeds_present=with_bleeds,
                peak_V=float(max(pa)),end_V=float(pa[-1]),analytic_end_V=expected,
                feed_at_10ms_A=at_10ms(-source_i),main_drop_at_10ms_V=at_10ms(raw-feed),
                bypass_drop_at_10ms_V=at_10ms(pre-pa),crossed_350_s=crossing,analytic_crossing_s=predicted_crossing)


def main():
    fixed = read('feed-interruption-margin')['resistance_range_ohm'][0]
    cap = read('interruption-charge')['surviving_F']
    precharge = 6800 * .93
    rows = [trial(raw,main,bypass,bleed,fixed,precharge,cap)
            for raw,main,bypass,bleed in product((440,550),(False,True),(False,True),(False,True))]
    # Isolated, low-energy contact network only. Omit the detector taps, regulator
    # and storage bank; each forward rectifier gets a conservative 0–2 V allowance.
    high = read('feed-interruption-margin')['resistance_range_ohm'][1]
    fixture = dict(supply_V=[8.1,9.9],series_test_ohm=[990,1010],
                   main_open_ceiling_A=5e-6,
                   precharge_only_A=[(8.1-2)/(1010+high+1.5+6800*1.07),
                                     9.9/(990+fixed+precharge)+1e-6],
                   both_on_A=[(8.1-4)/(1010+high+3),9.9/(990+fixed)])
    assert fixture['main_open_ceiling_A']<fixture['precharge_only_A'][0]
    assert fixture['precharge_only_A'][1]<fixture['both_on_A'][0]
    receipt = dict(low_voltage_fixture=fixture,fixed_ohm=fixed,precharge_low_ohm=precharge,cap_F=cap,
                   start_V=TRIP_V,command_s=OPEN_S,end_s=END_S,rows=rows)
    (RESULTS/'cutoff-contact-faults.json').write_text(json.dumps(receipt,indent=1)+'\n')


if __name__=='__main__':
    main()
