"""Distinguish shunt gate injection from a falling PA340 rail at the receiver."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import argparse

import numpy as np

import check_pa_tracking_clamp as tracking


def measure(job, *, port_bleed_ohm=None, sense_ref_V=None):
    models, sign, collapse, delay_us, ramp_us, stagger_us, stop_ms, step_us = job
    pa = tracking.pa
    deck = pa.build((*models[:3], True, 2, 'both', 320, 0))
    deck = tracking.circuit(tracking.feedback(deck, 10, sign, 12.5*(1+.1*sign), 267, .02515),
                            'tracking', models, 130)
    if port_bleed_ohm is not None:
        deck = pa.replace_line(deck, 'RBLEED port 0 1meg', f'RBLEED port 0 {port_bleed_ohm}')
    if sense_ref_V is not None:
        deck = pa.replace_line(deck, 'VPORTREF7 portref7 0 2.5', f'VPORTREF7 portref7 0 {sense_ref_V}')
    deck = pa.replace_line(deck, 'VREC supply 0 PWL(0 320 1m 320 2m 0)', 'VREC supply 0 320')
    if collapse:
        deck = pa.replace_line(deck, 'VHV8 supply chiprail8 0',
                               'VHV8 chiprail8 0 PWL(0 320 1m 320 1.008m 0)')
    for suffix, offset in (('', delay_us), ('B20', delay_us + stagger_us)):
        start = 1000 + offset
        old = f'Vctl13{suffix} cmd13{suffix} island13{suffix} -18'
        deck = pa.replace_line(deck, old, old.rsplit(' ', 1)[0] +
                               f' PWL(0 -18 {start:.10g}u -18 {start+ramp_us:.10g}u 0)')
    sp = pa.pedal.gain.sp
    sp.load(deck)
    sp.cmd('save v(fx_return) v(chiprail8) v(preout)')
    sp.cmd(f'tran 1u {stop_ms}m 0 {step_us}u')
    t, receiver, rail = (np.array(sp.vector(k)) for k in ('time', 'v(fx_return)', 'v(chiprail8)'))
    if t[-1] < stop_ms*.001-1e-9 or abs(rail[-1]-(0 if collapse else 320)) > .001:
        raise ValueError('Incomplete rail trajectory')
    delta = receiver-receiver[0]
    index = int(np.argmax(abs(delta)))
    sp.cmd('destroy all')
    return dict(resistor_corner=sign, collapse=collapse, command_delay_us=delay_us,
                ramp_us=ramp_us, stagger_us=stagger_us, stop_ms=stop_ms, max_step_us=step_us,
                receiver_peak_V=float(abs(delta[index])), signed_peak_V=float(delta[index]),
                initial_receiver_V=float(receiver[0]), receiver_at_peak_V=float(receiver[index]),
                final_receiver_V=float(receiver[-1]),
                peak_after_loss_us=float(1e6*t[index]-1000), deck_sha256=sha256(deck.encode()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav199','pnp'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    models = (args.sic,args.us1g,args.bav199,args.pnp)
    cases = [
        (models, sign, fault, 0, ramp, 0, 1.2, .05)
        for sign, fault, ramp in product((-1, 1), (False, True), (.1,.5,2.))]
    cases.extend((models, sign, True, delay, .1, stagger, 1.2, .05)
                 for sign, (delay, stagger) in product((-1,1), ((0,.3),(0,1.),(.5,0),(2.,0))))
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(measure, cases))
    # Extend the lowest worst-corner zero-warning result and the unchanged control.
    worst = {}
    for row in rows:
        if row['collapse'] and row['command_delay_us'] == 0:
            key = row['ramp_us'], row['stagger_us']
            worst[key] = max(worst.get(key, 0), row['receiver_peak_V'])
    best = min(worst, key=worst.get)
    more = [(models, sign, True, 0, ramp, stagger, 8, .025)
            for sign in (-1,1) for ramp, stagger in sorted({(.1,0),best})]
    with ProcessPoolExecutor(max_workers=2) as pool:
        refined = list(pool.map(measure, more))
    result = dict(checkpoint='CB-215', circuit='CB-189 tracking clamp at 85 C, 320 V',
                  rows=rows, refined=refined, hardware_verified=False)
    path = Path(__file__).resolve().parents[2]/'simulation/pa-mute-edges.json'
    path.write_text(json.dumps(result, indent=1)+'\n')
