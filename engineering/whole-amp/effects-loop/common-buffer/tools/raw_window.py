"""CB-092. Exercise every single divider-resistor failure against the raw B+ window."""
from itertools import product
from math import inf
import json

from cold_monitor_inputs import single_faults
from output_thermal_budget import RESULTS

ARM = (.9988, 1.0012)


def sense_bounds(raw, upper, lower, arm=ARM, tap_leak=40e-9):
    # Four parallel ground resistors give a hard zero if any one shorts.
    if lower == 0:
        return (0., 0.)
    pins = []
    for top_scale, bottom_scale, bias in product(arm, arm, (-tap_leak, tap_leak)):
        top = upper * top_scale
        bottom = lower * bottom_scale
        pins.append((raw/top + bias) / (1/top + 1/bottom))
    return min(pins), max(pins)


def low_reference(upper, lower, arm=ARM):
    if lower == 0 or upper == 0:
        return (0., 0.) if lower == 0 else (2.5*.991, 2.5*1.009)
    pins = [(ref/(upper*t) + bias)/(1/(upper*t) + 1/(lower*b))
            for ref, t, b, bias in product((2.5*.991, 2.5*1.009), arm, arm, (-20e-9, 20e-9))]
    return min(pins), max(pins)


def run(element=115000, count=4, arm=ARM, tap_leak=40e-9):
    upper_ohms = element*count
    ordinary = low_reference(10000, 10000, arm)
    cases = [(fault, top, bottom, ordinary) for fault, (top, bottom, _) in single_faults(upper_ohms, 2500, False, count)]
    for fault, upper, lower in [('ref top open',inf,10000), ('ref top short',0,10000),
                                ('ref bottom open',10000,inf), ('ref bottom short',10000,0)]:
        cases.append((fault,upper_ohms,2500,low_reference(upper,lower,arm)))
    high = (2.5*.991-.006, 2.5*1.009+.006)
    rows = []
    for fault, upper, lower, ref in cases:
        for raw in (0,340,440,450,550):
            lo, hi = sense_bounds(raw, upper, lower, arm, tap_leak)
            lower_min, lower_max = ref[0]-.006, ref[1]+.006
            # Use independent threshold envelopes, conservative even though the reference is shared.
            rows.append(dict(fault=fault,raw_V=raw,pin_min_V=lo,pin_max_V=hi,
                             guaranteed_valid=lo>lower_max and hi<high[0],
                             guaranteed_veto=hi<lower_min or lo>high[1],
                             old_upper_only_can_enable=lo<high[1]))
    def trips(ref):
        v = [vref*(1+upper_ohms*t/(2500*b))-bias*upper_ohms*t
             for vref,t,b,bias in product(ref,arm,arm,(-tap_leak,tap_leak))]
        return [min(v), max(v)]
    return dict(low_trip_V=trips((ordinary[0]-.006, ordinary[1]+.006)),
                high_trip_V=trips(high),rows=rows)


if __name__ == '__main__':
    (RESULTS/'raw-window.json').write_text(json.dumps(run(),indent=1)+'\n')
