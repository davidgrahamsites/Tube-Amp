"""Bound the U4-input hard short with a current limiter and finite local charge."""
from itertools import product
import json
from math import exp

from reservoir_delivery import RESULTS

PAIR = (4.7, 3.9)
BANK_V = (16., 27.)
# TI's 30 kohm limit points scaled to an in-range 29.9 kohm, 0.1% setting.
LIMIT_A = (.54 * 30 / (29.9 * 1.001), .66 * 30 / (29.9 * .999))
DELAY_S = 4.5e-6
LATCH_S = .202
LOCAL_F = 1e-6


def installed(r, sign):
    return r + sign * (1.01 * 1.006 * (1.005 * r + .05) - r)


def fault(voltage, limit, state, signs, pair=PAIR, local_cap_F=LOCAL_F):
    r1, r2 = (installed(r, s) for r,s in zip(pair, signs, strict=True))
    if state == 'R801_short':
        r1 = .001
    if state == 'R802_short':
        r2 = .001
    resistance = r1 + r2
    initial = voltage / resistance
    assert initial > 2 * LIMIT_A[1] and initial < 45
    tau = resistance * local_cap_F
    # Until fast trip, impose the full source voltage. Then hold the largest
    # timer interval at constant current and allow the 1 uF OUT cap to decay.
    # i(t) = limit + (initial-limit)*exp(-t/tau).
    excess = initial - limit
    i_end = limit + excess * exp(-LATCH_S / tau)
    amp2s = (initial**2 * DELAY_S + limit**2 * LATCH_S
             + 2 * limit * excess * tau * (1-exp(-LATCH_S / tau))
             + excess**2 * tau / 2 * (1-exp(-2 * LATCH_S / tau))
             + i_end**2 * tau / 2)
    efuse_j = limit * ((voltage - limit * resistance) * LATCH_S
                        - resistance * excess * tau * (1-exp(-LATCH_S / tau)))
    return dict(raw_V=voltage, clamp_A=limit, state=state, feed_ohm=[r1,r2],
                initial_feed_A=initial, resistor_energy_J=[r1*amp2s, r2*amp2s],
                resistor_limited_W=[r1*limit**2,r2*limit**2],
                maximum_eFuse_W=limit*(voltage-i_end*resistance), eFuse_limit_J=efuse_j,
                C202_local_discharge_J=.5*330e-9*voltage**2)


def main():
    rows = [fault(v, i, state, signs) for v,i,state,signs in
            product(BANK_V, LIMIT_A, ('intact','R801_short','R802_short'),product((-1,1),repeat=2))]
    maxima = dict(feed_peak_A=max(r['initial_feed_A'] for r in rows),
                  resistor_energy_J=[max(r['resistor_energy_J'][k] for r in rows) for k in range(2)],
                  resistor_limited_W=[max(r['resistor_limited_W'][k] for r in rows) for k in range(2)],
                  maximum_eFuse_W=max(r['maximum_eFuse_W'] for r in rows),
                  maximum_eFuse_limit_J=max(r['eFuse_limit_J'] for r in rows))
    report = dict(checkpoint='CB-146', candidate='TPS26630RGET, open MODE, 29.9 kohm 0.1% ILIM, 4.7 + 3.9 ohm RS02B',
                  source='https://www.ti.com/lit/ds/symlink/tps2663.pdf',
                  assumptions='Fixed 16/27 V source. Hard short after both feed resistors. Idealised 4.5 us voltage interval, current-limited interval up to 202 ms, then ideal latched disconnect. Output capacitance 1 uF charged to full rail. Separate local energy at C202. Ignores inductance, sub-microsecond switching, thermal shutdown, limit-loop settling and startup. TI current-limit accuracy at 1 V differential extrapolated to fault conditions. These energies and powers are conditional, not a specified SOA.',
                  limit_A=LIMIT_A, fast_delay_s=DELAY_S, limit_time_s=LATCH_S, output_cap_F=LOCAL_F,
                  maxima=maxima, cases=rows)
    print(maxima)
    (RESULTS/'protected-input-short.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
