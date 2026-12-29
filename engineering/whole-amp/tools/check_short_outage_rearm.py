"""Replay physical opening, fresh charge decisions and late primary cutoff after 20 ms loss."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import re
import numpy as np

from check_bypass_short_outage import LOSS, SIM, replay
from check_charge_agreement import sample
from check_charge_rearm import Rearm, Reading
from check_ht_precharge import simulate
from check_screen_start_clamp import read_model, SHA

GAP=.020
RESTORE=LOSS+GAP


def recovered(frequency,t,heater):
    # Start counting at a rising positive threshold crossing following power
    # restoration. The next two cycles must each contain one negative crossing.
    t,heater=t[t>RESTORE],heater[t>RESTORE]
    pos=t[1:][(heater[:-1]<=1.51)&(heater[1:]>1.51)]
    neg=t[1:][(heater[:-1]>=-1.51)&(heater[1:]< -1.51)]
    for a,b,c in zip(pos,pos[1:],pos[2:]):
        valid=all(.95/frequency<=end-start<=1.05/frequency and
                  np.count_nonzero((neg>start)&(neg<end))==1 for start,end in ((a,b),(b,c)))
        if valid:
            return float(c-RESTORE)
    raise ValueError('No two complete cycles after restoration')


def run(job,model,loads):
    prior=job['held']
    hz=60 if prior['mains_V']==120 else 50
    detect=job['detectors']['working']['late']['first_clear_s']
    profile=prior['profile']
    case=(prior['mains_V'],prior['phase_deg'],GAP,profile,loads[profile],'held',model)
    origin=replay(case,line_scale=job['line_scale'],heater_probe=partial(recovered,hz))['heater_detection']
    times=(origin+1.5,origin+3.)
    # Use the later opening for both contacts. Keep physical commands relative
    # to LOSS before power return and relative to RESTORE for the new starts.
    opened=max(job['guarded']['step_earlier']['delay_after_loss_s'])
    def solve(block_step):
        def command(stage):
            changes=[(LOSS+opened,0)]
            if block_step is None or stage<block_step:
                changes.append((RESTORE+times[stage]+.006,1))
            if block_step==1 and stage==0:
                changes.append((RESTORE+times[1]+.0118311,0))
            points=['0 1']
            old=1
            for when,value in changes:
                points.extend((f'{when} {old}',f'{when+.0001} {value}'))
                old=value
            return 'PWL('+' '.join(points)+')'
        def change(deck):
            deck,n=re.subn(r'^Vallow command 0 .*$', 'Vallow command 0 '+command(1),deck,flags=re.M)
            assert n==1
            return deck.replace('.end',f'Vst_on st_on 0 {command(0)}\nSst charge midstep st_on 0 bypass_model\nRst midstep main 180\n.end')
        return simulate((case[0],case[1],680.,times[1]+.006,'open'),end=RESTORE+times[1]+.10,
                        restart=dict(lost_s=LOSS,restore_s=RESTORE,load_ohm=loads[profile]),
                        guard_model=model,line_scale=job['line_scale'],bank_factor=1.2,film_factor=1.1,
                        contact_ohm=.5, charge_probe=partial(sample,times),supply_change=change,
                        cut_s=None if block_step is None else RESTORE+times[block_step]+.020)
    forced=solve(None)
    guarded={}
    outcomes={}
    for label,gain in (('working',1),('half',.5)):
        state=Rearm(hz)
        state.restore(origin)
        denied=None
        for stage,(at,m) in enumerate(zip(times,forced['independent_charge'])):
            seq=round((at-origin)*hz)
            frame=[Reading(state.epoch,seq,at-1/hz,at,m[k]) for k in ('peak_A','peak_V','small_half_A')]
            state.clock(at,seq,*frame,gain=gain)
            if state.trip:
                denied=stage
                break
        if denied is not None and denied not in guarded:
            guarded[denied]=solve(denied)
        result=forced if denied is None else guarded[denied]
        outcomes[label]=dict(blocked_at_step=None if denied is None else denied+1, coils=state.coils,
                             winding_max_Arms=result['max_1cycle_A'],bank_final_V=result['main_final_V'])
    return dict(line_scale=job['line_scale'],mains_V=case[0],phase_deg=case[1],profile=profile,
                detected_s=detect,contacts_open_after_loss_s=opened,fresh_origin_after_return_s=origin,
                decisions_after_return_s=times,forced_samples=forced['independent_charge'],outcomes=outcomes)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model')
    model=read_model(p.parse_args().model)
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    rows=json.loads((SIM/'main-loss-latch.json').read_text())['rows']
    jobs=[r for r in rows if r['held']['gap_s']==GAP]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(partial(run,model=model,loads=loads),jobs))
    (SIM/'short-outage-rearm.json').write_text(json.dumps(dict(checkpoint='CB-287',rows=results,
        model_sha256=SHA,timing='Commands use two full restored heater cycles then 1.5 s and 3 s dwell. Physical closure is delayed 6 ms.',
        hardware_verified=False),indent=1)+'\n')
