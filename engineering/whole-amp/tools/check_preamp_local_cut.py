"""Size a local series cutoff against the charged preamp reservoir and both mains settings."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
from math import exp, log

import numpy as np

from check_early_rail_start import SIM, TIMES, change_supply
from check_ht_precharge import simulate
from check_screen_start_clamp import read_model

TRIP = 297.4  # Round the later HD-011 threshold upward, in volts.
RAW_LIMIT = 550.
FEED_MIN = 646.
DELAY = .000150


def bounds(cap, delay):
    # Ignore all discharge loads. Allow the entire raw step to couple through
    # 1 nF of stray capacitance after opening, even when the source is steady.
    feed_peak = RAW_LIMIT-(RAW_LIMIT-TRIP)*exp(-delay/(FEED_MIN*cap))
    injected = RAW_LIMIT*1e-9/cap
    return dict(cap_F=cap,delay_s=delay,peak_bound_V=feed_peak+injected,
                stray_step_V=injected,time_to_300_s=FEED_MIN*cap*log(
                    (RAW_LIMIT-TRIP)/(RAW_LIMIT-(300.-injected))))


def supply(net, mode, count, cut):
    net=change_supply(net,mode,-1)
    start='R35 screen feed 646.0'
    assert net.splitlines().count(start)==1
    command = '1' if cut is None else f'PWL(0 1 {cut-1e-6:.12f} 1 {cut:.12f} 0)'
    branch=f'''R35 screen local_drain 646
Vpermission permission 0 {command}
Slocal local_drain feed permission 0 local_switch
.model local_switch SW(Ron=5 Roff=1T Vt=.5 Vh=.01)
Bdark local_drain feed I=.0001*tanh(V(local_drain,feed)/.5)
Cstray local_drain feed 1n
Dbody feed local_drain body
.model body D(Is=1n N=1.2 Rs=.5)'''
    if count==1:
        assert net.splitlines().count('C25 pre 0 45.0u')==1
        net=net.replace('C25 pre 0 45.0u\n','')
    return net.replace(start+'\n',branch+'\n')


def measure(time,raw,pre,early,href):
    above=np.flatnonzero(pre>=TRIP)
    crossing=None
    if len(above):
        i=int(above[0])
        crossing=float(np.interp(TRIP,pre[i-1:i+1],time[i-1:i+1]))
    return dict(trip_crossing_s=crossing,pre_peak_V=float(max(pre)),early_peak_V=float(max(early)),
                raw_peak_V=float(max(raw)),final_pre_V=float(pre[-1]))


def trial(case,model,cut=None,step=50e-6):
    nominal,scale,mode,count=case
    job=(nominal,0,680*.99,TIMES[1]+.006,'timed')
    data=simulate(job,end=4.,bank_factor=.8,film_factor=.9,guard_model=model,line_scale=scale,
        contact_ohm=.5,stages=[(TIMES[0]+.006,180*.99)],sample_step_s=step,
        supply_change=partial(supply,mode=mode,count=count,cut=cut),preamp_probe=measure)
    return data['preamp']


def pair(case,model,step=50e-6):
    # Derive the trip from an uncut replay with the same initial state and
    # series impedance. The cutoff remains open for the rest of the trial.
    welded=trial(case,model,step=step)
    crossing=welded['trip_crossing_s']
    assert crossing is not None
    opened=trial(case,model,cut=crossing+DELAY,step=step)
    return dict(selector_V=case[0],scale=case[1],mode=case[2],remaining_caps=case[3],
                sampled_time_step_s=step,welded=welded,opened=opened)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('us1m')
    model=read_model(parser.parse_args().us1m)
    cases=list(product((120,220),(1.,1.1),('through_at_start','through_after_charge'),(1,2)))
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(partial(pair,model=model),cases))
    idx=max(range(len(rows)),key=lambda i:rows[i]['opened']['pre_peak_V'])
    fine=pair(cases[idx],model,step=12.5e-6)
    calc=[bounds(cap,delay) for cap,delay in product((45e-6,90e-6),(DELAY,.00045,.00075))]
    assert all(row['opened']['pre_peak_V']<300<row['welded']['pre_peak_V'] for row in [*rows,fine])
    assert abs(fine['opened']['pre_peak_V']-rows[idx]['opened']['pre_peak_V'])<.15
    assert bounds(45e-6,DELAY)['peak_bound_V']<300<bounds(45e-6,.00045)['peak_bound_V']
    result=dict(checkpoint='CB-337',hardware_verified=False,trip_used_V=TRIP,
                fixed_diagnostic_input_V=RAW_LIMIT,independent_off_time_allocation_s=DELAY,
                bounds=calc,loaded_mains=rows,refined=fine,
                leakage_trial_A=100e-6,off_state_feed_equilibrium_V_with_78k_only=.0001*78000,
                scope='A separate forward-blocking switch ahead of every regulator and bias feed is idealized. '
                      'The input monitor uses a separate supply path. The open command follows the same uncut '
                      'reservoir trajectory by 150 us. Pin-to-pin detection, supply supervision, latch/reset, '
                      'switching overshoot and MOSFET safe operating area are separate checks. No credit for a '
                      'primary interruption. One reservoir capacitor open is included; both open is outside this case.')
    (SIM/'preamp-local-cut.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
