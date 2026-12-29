"""Replay healthy starts and startup faults with a late winding trip and primary contact."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import SHA, read_model

SIM = AMP/'simulation'


def run(job):
    mode, load, nominal, phase, resistance, model = job
    restore = 3. if load else 0.
    restart = dict(lost_s=2.,restore_s=restore,load_ohm=load) if load else None
    case = (nominal,phase,680.,3.006,'closed' if mode=='cold_final_weld' else 'timed')
    setup = dict(end=restore+3.4,bank_factor=1.2,film_factor=1.1,restart=restart,
                 stages=[(1.506,resistance)],guard_model=model,contact_ohm=.5,
                 welded_stage=0 if mode=='cold_stage_weld' else None,
                 contact_duty=True,sense_underread_A=.005276)
    initial = simulate(case,**setup)
    row = dict(mode=mode,parallel_ohm=resistance,uninterrupted=initial)
    late = initial['first_late_trip_s']
    if late is not None:
        command = late+.020
        row['cut_after_restore_s'] = command
        row['opened'] = simulate(case,**setup,cut_s=restore+command)
    return row


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    modes={'cold':None,'cold_stage_weld':None,'cold_final_weld':None,
           'muted_idle':loads['muted_idle'],'mute_failed_playing':loads['playing_load']}
    jobs=[(mode,load,m,p,r,model) for mode,load in modes.items()
          for m,p,r in product((120,220),(0,90),(180.,220.))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(run,jobs))
    (SIM/'ht-restart-shutdown.json').write_text(json.dumps(dict(checkpoint='CB-269',model_sha256=SHA,
        early_Arms=.4275,late_Arms=.4725,allowed_underread_A=.005276,actuation_s=.020,
        results=results,hardware_verified=False),indent=1)+'\n')
