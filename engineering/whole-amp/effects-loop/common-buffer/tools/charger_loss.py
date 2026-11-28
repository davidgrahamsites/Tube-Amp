"""CB-032. A short ahead of the regulator with finite reserve impedance."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

import fixed_gain as gain
from vendor_bridge import DIODE_SHA
from charge_ready import window

FLOOR = 1.94
TRIP = window(40400)['falling'][0]
FAULT = 10e-6
STOP = 0.004


def first_crossing(time, values, level):
    falling = np.flatnonzero((values[:-1] >= level) & (values[1:] < level))
    if not falling.size:
        return None
    i = falling[0]
    fraction = (level-values[i])/(values[i+1]-values[i])
    return float(time[i]+fraction*(time[i+1]-time[i]))


def run(card, initial, temp, delay_us, cap_scale, step_us=.25, *, blocker=None, mode="mute", source_V=3):
    # Applied reverse-conduction durations model the blocker's unknown impulse response.
    # A 50 ns falling supply and an abrupt EN low impose the input short at the connector.
    recovery = FAULT + (delay_us + .05)*1e-6
    gate = {'mute':'1', 'play':'0', 'handover':f'PWL(0 0 {FAULT+80e-6} 0 {FAULT+80.04e-6} 1)'}[mode]
    reverse_path = ('Binput source local I=pos(v(source,local))/.25-pos(v(local,source))*(v(block)/.25+1e-4)'
                    if blocker is None else 'Dinput source local DI_B340LA\n'+blocker)
    feed_r = .05 if blocker is None else .20
    deck = f"""Charger short, local storage and regulator input
.func pos(x) {{(x+sqrt(x*x+1e-12))/2}}
Ven en 0 PWL(0 1 {FAULT} 1 {FAULT+50e-9} 0)
Vfeed feed 0 PWL(0 {source_V} {FAULT} {source_V} {FAULT+50e-9} 0)
Vblock block 0 PWL(0 1 {recovery} 1 {recovery+10e-9} 0)
Rwire feed source {feed_r}
{reverse_path}
Cin local 0 1u
Riq local 0 2000
Breg local terminal I=.19355*tanh(400*pos({initial}-v(terminal)))*v(en)
Bback terminal local I=pos(v(terminal,local))/.08
Cstray terminal 0 100p
Lcommon terminal top .25n
Lbulk top arm 10n
Rbulk arm bulk .168
Cbulk bulk 0 {2640e-6*cap_scale}
Llocal top arm2 .25n
Rcer arm2 ceramic .15375
Ccer ceramic 0 {8e-6*cap_scale}
Rpreload terminal 0 200
Rfeedback terminal 0 8618
Rready terminal 0 50400
Rother terminal 0 2075
Vgate gate 0 {gate}
Blimit terminal hi I=v(terminal,hi)*(1e-10+v(gate)/3.38)
Da hi n1 DI_US1G
Db n1 0 DI_US1G
Dc hi n2 DI_US1G
Dd n2 0 DI_US1G
{card}
.temp {temp}
.options method=gear reltol=1e-5
.end"""
    sp=gain.sp
    sp.cmd('destroy all')
    sp.load(deck)
    sp.cmd('save v(terminal) v(bulk) v(local) i(vfeed)')
    sp.cmd(f'tran {step_us}u {STOP} 0 {step_us}u')
    time=np.array(sp.vector('time'))
    assert len(time)>1 and time[-1]>=STOP*.99999, (initial,temp,delay_us,cap_scale,sp.logs[-5:])
    bank=np.array(sp.vector('v(terminal)'))
    bulk=np.array(sp.vector('v(bulk)'))
    reverse=np.maximum(np.array(sp.vector('i(vfeed)')),0)
    trip=first_crossing(time,bank,TRIP)
    floor=first_crossing(time,bank,FLOOR)
    assert trip is None or floor is None or trip<=floor
    return dict(setpoint_V=initial,temp_C=temp,reverse_window_us=delay_us,storage_scale=cap_scale,
                step_us=step_us,initial_terminal_V=bank[0],initial_bulk_V=bulk[0],
                floor_after_loss_us=None if floor is None else (floor-FAULT)*1e6,
                trip_to_floor_us=None if floor is None or trip is None else (floor-trip)*1e6,
                mode=mode,source_V=source_V,initial_regulator_input_V=sp.vector('v(local)')[0],
                terminal_before_80us_V=np.interp(FAULT+79.99e-6,time,bank),terminal_5us_V=np.interp(FAULT+5e-6,time,bank),
                bulk_5us_V=np.interp(FAULT+5e-6,time,bulk),
                reverse_peak_A=max(reverse),reverse_charge_uC=np.trapezoid(reverse,time)*1e6)


def main(path):
    raw=Path(path).read_bytes()
    assert sha256(raw).hexdigest()==DIODE_SHA
    card='.MODEL DI_US1G'+raw.decode().split('.MODEL DI_US1G',1)[1]
    rows=[run(card,*spec) for spec in product((1.95,2.052,2.075),(-25,85,125),(0,1,10,100,7000),(1,1.5))]
    fine=[run(card,1.95,125,delay,1,.025) for delay in (0,1,10,100)]
    data=dict(diode_sha256=DIODE_SHA,falling_threshold_V=TRIP,floor_V=FLOOR,
              input_path_ohm=.3,worst_reverse_regulator_path_ohm=.08,local_input_uF=1,
              conditional_source_current_A=.19355,rows=rows,refined=fine)
    (gain.MODULE/'results/charger-loss.json').write_text(json.dumps(data,indent=1,default=float)+'\n')


if __name__=='__main__':
    main(sys.argv[1])
