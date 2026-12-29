"""Bound a separate SCR dump after the individual EL34 screen resistors."""
import argparse
from itertools import product
import json
import math
from pathlib import Path

import numpy as np
from check_screen_start_clamp import read_model, SHA
import spice_runtime as sp

SIM = sp.OUT
RTOP = 4e6
RBOTTOM = 3920+40.2
TOL = .0035


def threshold(ref, high):
    ratio = (1+TOL)/(1-TOL) if high else (1-TOL)/(1+TOL)
    bias_error = 25e-9*RTOP*(1+TOL)
    return ref*(1+RTOP/RBOTTOM*ratio) + (bias_error if high else -bias_error)


def envelope(cap, delay, late, raw=500):
    # Both 2.2 k branches at -5%, diode drop set to zero when charging C
    # to maximize the rise. Add the indicated forward drop at the observed pin.
    tau = 2200*.95/2 * cap*.9
    gain = 1+RTOP*(1+TOL)/(RBOTTOM*(1-TOL))
    start = late + .010*gain  # Allocate TI's timing-test overdrive before starting the clock.
    node = raw-(raw-start)*math.exp(-delay/tau)
    return dict(cap_F=cap,delay_s=delay,or_peak_bound_V=node,
                pin_to_cathode_bound_V=node+1.7+1,
                limit_time_s=tau*math.log((raw-start)/(raw-(450-1.7-1))))


def replay(model, legs, delay, threshold_V, *, minimum_feed_ohm=2090, overdrive_V=None, divider_ohm=RTOP+RBOTTOM, raw=500, dump_ohm=3333):
    # Independent dynamic check using the nominal US1M vendor model and min C.
    # Simulate the delayed effective actuation with a switch and SCR on-voltage.
    gain=1+RTOP*(1+TOL)/(RBOTTOM*(1-TOL))
    def run(fire):
        ctrl='0' if fire is None else f'PWL(0 0 {fire} 0 {fire+1e-8} 1)'
        lines=['screen backup fault step',f'Vraw raw 0 PWL(0 375 100u 375 100.01u {raw})',
               f'Vcommand k 0 {ctrl}','Sdump a scr k 0 SWdump','Vf scr 0 1.95',
               '.model SWdump SW(Ron=.1 Roff=1T Vt=.5 Vh=.1)',f'Rdump node a {dump_ohm}',
               'Cpeak node 0 297n',f'Rdiv node 0 {divider_ohm}',model]
        for i in range(legs):
            lines.extend((f'Rfeed{i} raw pin{i} {minimum_feed_ohm}',f'Dor{i} pin{i} node DI_US1M'))
        sp.load('\n'.join(lines+['.options reltol=1e-5','.end']))
        sp.cmd('save v(pin0) v(node) v(a)')
        sp.cmd('tran .1u 2m 0 .1u')
        t=np.array(sp.vector('time')); pin=np.array(sp.vector('v(pin0)'))
        node=np.array(sp.vector('v(node)'));a=np.array(sp.vector('v(a)'))
        assert t[-1] >= .001999
        sp.cmd('destroy all')
        return t,pin,node,(node-a)/3333
    t,_,node,_=run(None)
    ready=t[np.flatnonzero(node>=threshold_V+(.010*gain if overdrive_V is None else overdrive_V))[0]]
    t,pin,node,i=run(ready+delay)
    return dict(legs=legs,delay_s=delay,actuate_after_step_s=float(ready+delay-.0001),
                peak_pin_V=float(max(pin)),peak_dump_A=float(max(i)),
                final_pin_V=float(pin[-1]),final_dump_A=float(i[-1]))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('model')
    model=read_model(p.parse_args().model)
    low,late=threshold(.396,False),threshold(.404,True)
    env=[envelope(c,d,late) for c,d in product((100e-9,220e-9,330e-9),(50e-6,100e-6,200e-6))]
    dynamic=[replay(model,n,d,late) for n,d in product((1,2),(50e-6,100e-6,200e-6))]
    heat=[]
    for n,r1,r2,rd in product((1,2),(2090,2310),(2090,2310),(3267,3333)):
        feeds=[r1,r2][:n]
        req=1/sum(1/r for r in feeds)
        total=500/(rd+req)  # zero diode/SCR drop gives largest fault current
        heat.append(dict(legs=n,screen_ohm=feeds,dump_ohm=rd,current_A=total,
                         dump_pair_W=rd*total**2,screen_worst_W=max((total*req)**2/r for r in feeds)))
    # False-trigger/response thresholds are independent of the 375 V regulator feedback.
    assert low>390 and late<420
    assert all(r['pin_to_cathode_bound_V']<450 for r in env if r['cap_F']==330e-9 and r['delay_s']<=.0001)
    assert all(r['peak_pin_V']+1<450 for r in dynamic if r['delay_s']<=.0001)
    assert any(r['peak_pin_V']+1>450 for r in dynamic if r['delay_s']==.0002)
    (SIM/'screen-backup-dump.json').write_text(json.dumps(dict(checkpoint='CB-299',hardware_verified=False,
        steering_model_sha256=SHA,trip_window_V=[low,late],upper_rail_trial_V=500,
        early_overdrive_V=.010,diode_bound_V=1.7,cathode_negative_allowance_V=1.0,
        envelope=env,dynamic=dynamic,static_heat=heat),indent=2)+'\n')
