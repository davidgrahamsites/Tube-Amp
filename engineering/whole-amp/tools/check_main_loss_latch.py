"""Apply the three capacitor timers to main-winding traces, then replay contact opening."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
import math
import numpy as np

from check_bypass_short_outage import LOSS, SIM, replay
from check_heater_loss_window import charge_delay
from check_screen_start_clamp import read_model, SHA


def first_crossing(t, charging, parts):
    # Each segment is one uninterrupted charging or discharging interval.
    changes=np.flatnonzero(charging[1:] != charging[:-1])+1
    starts=np.r_[0,changes]
    ends=np.r_[changes,len(t)-1]
    v=0.
    for a,b in zip(starts,ends):
        rising=charging[a]
        r=parts['charge_ohm'] if rising else parts['discharge_ohm']
        target=(parts['rail_V'] if rising else 0.)+parts['leak_A']*r
        duration=t[b]-t[a]
        if rising and v<parts['threshold_V']:
            wait=charge_delay(parts,v)
            if wait<=duration and t[a]+wait>LOSS-.05:
                return float(t[a]+wait-LOSS)
        v=target+(v-target)*math.exp(-duration/(r*parts['capacitance_F']))
    return None


def observe(window,t,voltage,stuck=None):
    mask=(t>=LOSS-.12)&(t<=LOSS+.09)
    t,voltage=t[mask],voltage[mask]
    out={}
    for corner in ('early','late'):
        low,high=window['sense_threshold_magnitude_V']
        threshold=high if corner=='early' else low
        pos=voltage>threshold
        neg=voltage < -threshold
        if stuck=='positive_on':
            pos=pos | (t>=LOSS)
        elif stuck=='negative_on':
            neg=neg | (t>=LOSS)
        timings={}
        for name,active in (('dark',~(pos|neg)),('positive',~pos),('negative',~neg)):
            timings[name]=first_crossing(t,active,window['timers'][name][corner+'_parts'])
        overlap=np.flatnonzero(pos & neg)
        timings['overlap']=float(t[overlap[0]]-LOSS) if overlap.size else None
        issued=[at for at in timings.values() if at is not None]
        delay=window['analog_logic_delay_budget_s'] if corner=='late' else 0
        out[corner]=dict(first_clear_s=min(issued)+delay if issued else None, crossings_s=timings)
    return out


def run(job,window,coil_s):
    case,line=job
    def monitor(t,v):
        return {name:observe(window,t,v,None if name=='working' else name)
                for name in ('working','positive_on','negative_on')}
    held=replay(case,line_scale=line,heater_probe=monitor)
    results=held.pop('heater_detection')
    for modes in results.values():
        assert all(r['first_clear_s'] is None or r['first_clear_s']>=-.0001 for r in modes.values())
    late=results['working']['late']['first_clear_s']
    guarded=None
    if late is not None:
        # Bracket open-order skew with the second contact taking its complete
        # 5 ms mechanical allocation and the other taking zero mechanical time.
        opened=late+coil_s
        guarded={}
        for name,delays in [('final_earlier',(opened+.005,opened)),
                            ('step_earlier',(opened,opened+.005))]:
            trial=replay(case,line_scale=line,release_delays=delays)
            guarded[name]=dict(delay_after_loss_s=delays,
                               max_Arms=trial['winding_one_cycle_A'],early_trip_s=trial['first_trip_s'])
    return dict(line_scale=line,held=held,detectors=results,guarded=guarded)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model')
    model=read_model(p.parse_args().model)
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    window=json.loads((SIM/'heater-loss-window.json').read_text())
    clamp=json.loads((SIM/'bypass-release-clamp.json').read_text())
    coil=max(r['electrical_s'] for r in clamp['rows'] if r['part']==clamp['candidate'])
    jobs=[((m,phase,gap,name,r,'held',model),line) for (name,r),m,phase,gap,line in
          product(loads.items(),(120,220),(0,90),(.001,.010,.020,.050),(.9,1.1))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(partial(run,window=window,coil_s=coil),jobs))
    (SIM/'main-loss-latch.json').write_text(json.dumps(dict(checkpoint='CB-285',model_sha256=SHA,
        coil_decay_s=coil,contact_allocation_s=.005,observer_step_s=.00002,rows=rows,
        scope='Single main-primary interruption with auxiliary observation and control power held up. Latched clear is imposed for the remainder of the 100 ms power replay.',
        hardware_verified=False),indent=1)+'\n')
