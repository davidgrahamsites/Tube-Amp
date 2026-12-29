"""Link the CB-008 PA pin divider to the CB-216 silent receiver fault."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from math import expm1
from pathlib import Path

import numpy as np

from check_pa_mute_edges import measure, tracking


def crossing(settings):
    rh, rl, ch, cl, threshold = settings
    k = rl / (rh + rl)
    a = ch / (ch + cl)
    tau_us = rh * k * (ch + cl) * 1e-6  # Ohms and pF to microseconds.
    def volts(t):
        return k * (320 - 40*t) + (a-k)*40*tau_us*expm1(-t/tau_us)
    lo, hi = 0., 8.
    assert volts(lo) > threshold > volts(hi)
    for _ in range(52):
        mid = (lo + hi)/2
        if volts(mid) > threshold:
            lo = mid
        else:
            hi = mid
    return (hi + lo)/2


def verify(settings):
    rh, rl, ch, cl, threshold = settings
    sp = tracking.pa.pedal.gain.sp
    sp.load(f"""Compensated divider on an 8 us pin fault
Vpin pin 0 PWL(0 320 1u 320 9u 0)
RH pin tap {rh}
RL tap 0 {rl}
CH pin tap {ch}p
CL tap 0 {cl}p
.end""")
    sp.cmd('save v(tap)')
    sp.cmd('tran .002u 9u 0 .002u')
    t = np.array(sp.vector('time')) * 1e6 - 1
    v = np.array(sp.vector('v(tap)'))
    sp.cmd('destroy all')
    assert t[-1] >= 7.999
    return float(np.interp(threshold, v[::-1], t[::-1]))


def receiver(job):
    models, bleed, case, delay, sign = job
    row = measure((models, sign, True, delay, .1, 0, 1.2, .025), port_bleed_ohm=bleed)
    return {**row, 'case':case}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav199','pnp'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    folder = Path(__file__).resolve().parents[2]/'simulation'
    nominal_bleed = json.loads((folder/'pa-port-bleed.json').read_text())['selected_for_test_ohm']
    nominal = (307200.,2490.,4.7,580.,290*2490/309690)
    tolerances = (.001,.001,.10,.10,.01)
    endpoints = [tuple(n*(1+s*t) for n,t,s in zip(nominal,tolerances,signs))
                 for signs in product((-1,1),repeat=5)]
    checks = []
    timings = {}
    for name, settings in [('early', min(endpoints,key=crossing)),('nominal',nominal),
                           ('late',max(endpoints,key=crossing))]:
        analytic = crossing(settings)
        simulated = verify(settings)
        assert abs(simulated-analytic) < .002
        timings[name] = simulated+.4
        checks.append(dict(case=name,values_ohm_pF_V=settings,analytic_us=analytic,
                           spice_us=simulated,command_us=timings[name]))
    timings.update({f'delay_{v}':v for v in (1,1.25,1.5,1.75)})
    models = args.sic,args.us1g,args.bav199,args.pnp
    jobs = [(models,nominal_bleed*1.02,name,delay,sign)
            for name,delay in timings.items() for sign in (-1,1)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(receiver,jobs))
    evidence = dict(checkpoint='CB-218', nominal_bleed_ohm=nominal_bleed, tolerances=tolerances,
                    downstream_allocation_us=.4, divider_checks=checks, rows=rows,
                    physical_timing_verified=False)
    (folder/'pa-pin-mute-timing.json').write_text(json.dumps(evidence,indent=1)+'\n')
