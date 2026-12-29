"""Recheck detector timing and resistor dissipation for the lower EL34 screen feeds."""
import argparse
from itertools import product
import json
import math

from check_screen_backup_dump import SIM, SHA, read_model, replay

FEED_OHM = 1800
DUMP_HALF_OHM = 1650
RAIL_V = 500
DIFFERENCE_V = 1.7 + 1  # diode drop and the permitted negative EL34 cathode excursion


def bounds(legs, cap_min, start, delay, raw=RAIL_V):
    tau = (.95 * FEED_OHM / legs) * cap_min
    peak = raw - (raw-start)*math.exp(-delay/tau) + DIFFERENCE_V
    deadline = tau*math.log((raw-start)/(raw-(450-DIFFERENCE_V)))
    return dict(feeds=legs, delay_s=delay, tau_s=tau, pin_to_cathode_V=peak, deadline_s=deadline)


def steady_fault(feeds, halves, raw=RAIL_V):
    source = 1/sum(1/r for r in feeds)
    load = sum(halves)
    current = raw/(source+load)  # upper current bound with zero junction drop
    resistor_voltage = current*source
    # Largest pin voltage with 1.95 V SCR, 1.7 V diode and -1 V cathode.
    pin = (raw-1.95-1.7)*load/(source+load)+1.95+DIFFERENCE_V
    return dict(feed_ohm=feeds,dump_ohm=halves,current_A=current,upper_pin_to_cathode_V=pin,
                feed_W=[resistor_voltage**2/r for r in feeds],feed_drop_V=resistor_voltage,
                dump_W=[r*current**2 for r in halves],dump_drop_V=[r*current for r in halves])


def check(diode, guard, raw):
    early,late=guard['trip_window_V']
    start,normal=guard['raw_for_timing_V'],guard['total_delay_s']
    rows=[]
    for legs,delay in product((1,2),(normal,100e-6,200e-6)):
        row=bounds(legs,297e-9,start,delay,raw)
        row['replay']=replay(diode,legs,delay,late,minimum_feed_ohm=.95*FEED_OHM,
                             divider_ohm=4.0249e6,overdrive_V=start-late,raw=raw)
        rows.append(row)
    thermal=[]
    for legs in (1,2):
        for feeds in product((.95*FEED_OHM,1.05*FEED_OHM),repeat=legs):
            for halves in product((.99*DUMP_HALF_OHM,1.01*DUMP_HALF_OHM),repeat=2):
                thermal.append(steady_fault(feeds,halves,raw))
    assert all(r['pin_to_cathode_V']<450 and r['replay']['peak_pin_V']+1<450 for r in rows if r['delay_s']==normal)
    assert any(r['pin_to_cathode_V']>450 and r['replay']['peak_pin_V']+1>450 for r in rows if r['delay_s']==200e-6)
    assert max(r['upper_pin_to_cathode_V'] for r in thermal)<450
    # Dropping below the earliest rising threshold does not establish a reset
    # without comparator hysteresis. Flag sustained conduction explicitly.
    return dict(step_V=[375,raw],
                detector_threshold_V=[early,late],minimum_cap_F=297e-9,delay_start_V=start,
                detection_plus_scr_s=normal,feed_nominal_ohm=FEED_OHM,dump_half_ohm=DUMP_HALF_OHM,
                peak_bounds_and_replays=rows,static_corners=thermal)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('us1m_model')
    diode=read_model(p.parse_args().us1m_model)
    guard=json.loads((SIM/'screen-guard-drive.json').read_text())
    # CB-309 found a 501.02 V post-trip choke excursion with a 500 V source.
    result=dict(checkpoint='CB-308',hardware_verified=False,model_sha256=SHA,**check(diode,guard,RAIL_V))
    result['extended_505V']=check(diode,guard,505)
    (SIM/'screen-feed-guard.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
