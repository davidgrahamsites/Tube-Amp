"""Qualify a separate two-diode main-heater pickup against a stuck sign indication."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import math
import numpy as np

from check_bypass_short_outage import LOSS, SIM, replay
from check_main_loss_latch import first_crossing
from check_heater_loss_window import charge_delay, timer_parts
from check_screen_start_clamp import SHA, read_model


def backup_parts(late, charge_nominal):
    base=timer_parts('dark',late)
    base['charge_ohm']=charge_nominal*(1.01 if late else .99)+(25 if late else 0)
    return base


def envelope(late):
    # Series resistor 4.7 k after each diode, 10 k bleed to ground. The 100 k /
    # 10 k divider references the separate comparator to the monitored 5 V.
    sign=-1 if late else 1
    rail=4.75 if late else 5.25
    top=100000*(1-sign*.0035)
    bottom=10000*(1+sign*.0035)
    thresh=rail*bottom/(top+bottom)+sign*.015
    series=4700*(1+sign*.01)
    bleed=10000*(1-sign*.01)
    vf=.25 if late else 1.15
    cm=.5 if late else -.5
    leak=sign*5e-6
    # At the selected threshold at most one arm is forward biased. With the
    # winding at zero, both legs stay below threshold even at maximum CM.
    vdiff=2*(thresh*(1+series/bleed)+leak*series+vf-cm)
    return dict(required_abs_heater_V=vdiff,threshold_V=thresh, diode_drop_V=vf,cm_V=cm)


def observe_backup(charge_r,t,heater):
    mask=(t>=LOSS-.12)&(t<=LOSS+.09)
    t,heater=t[mask],heater[mask]
    readings={}
    for name,late in [('early',False),('late',True)]:
        limit=envelope(late)['required_abs_heater_V']
        crossing=first_crossing(t,np.abs(heater)<limit,backup_parts(late,charge_r))
        readings[name]=None if crossing is None else crossing+(.0001 if late else 0.)
    return readings


def run(prior,model,loads,resistor,latency):
    nominal,phase=prior['nominal_V'],prior['phase_deg']
    case=(nominal,phase,.020,'playing_load',loads,'held',model)
    data=replay(case,heater_probe=partial(observe_backup,resistor))
    times=data['heater_detection']
    assert 0<times['early']<=times['late']<.020
    # The backup alone must catch the fault, regardless of which sign stuck.
    opening=times['late']+latency
    trial=replay(case,release_delays=(opening,opening))
    return dict(nominal_V=nominal,phase_deg=phase,clear_s=times,late_open_s=opening,
                guarded_Arms=trial['winding_one_cycle_A'],held_Arms=data['winding_one_cycle_A'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model')
    model=read_model(p.parse_args().model)
    prev=json.loads((SIM/'stuck-polarity-release.json').read_text())
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']['playing_load']
    dark=math.asin(envelope(False)['required_abs_heater_V']/(5.5*math.sqrt(2)))/(47*math.pi)
    trials=[]
    for r in (6800,7500,8200,9100,10000):
        early=charge_delay(backup_parts(False,r),.01)
        late=charge_delay(backup_parts(True,r))+.0001
        trials.append(dict(resistor_ohm=r,nuisance_margin_s=early-dark-.0001,latest_clear_s=late,
                           open_margin_s=.020-late-prev['late_coil_and_contact_s']))
    # Aim for at least 0.5 ms on both modeled timing boundaries.
    chosen=next(v for v in trials if min(v['nuisance_margin_s'],v['open_margin_s'])>=.0005)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(partial(run,model=model,loads=loads,resistor=chosen['resistor_ohm'],
                                   latency=prev['late_coil_and_contact_s']),prev['rows']))
    result=dict(checkpoint='CB-289',model_sha256=SHA,input_limits=[envelope(False),envelope(True)],
                longest_healthy_dark_s=dark,choices=trials,chosen=chosen,rows=rows,
                hardware_verified=False)
    (SIM/'rectified-loss-backup.json').write_text(json.dumps(result,indent=1)+'\n')
