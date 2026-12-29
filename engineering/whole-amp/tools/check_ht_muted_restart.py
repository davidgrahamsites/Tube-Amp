"""Compare one intermediate contact at muted idle and with the playing load."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import SHA, read_model

SIM = AMP/'simulation'


def run(job):
    name, load, nominal, phase, gap, branch, model = job
    restore = 2.+gap if load else 0.
    restart = dict(lost_s=2.,restore_s=restore,load_ohm=load) if load else None
    settings = dict(end=restore+3.35, bank_factor=1.2, film_factor=1.1, restart=restart,
                    stages=[(1.506,branch)],guard_model=model,contact_ohm=.5,contact_duty=True)
    case = (nominal,phase,680.,3.006,'timed')
    trial = simulate(case,**settings)
    return dict(profile=name,outage_s=gap,branch_ohm=branch,uninterrupted=trial)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    profiles=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    profiles={'cold_unloaded':None,**profiles}
    jobs=[(name,load,m,p,g,branch,model) for name,load in profiles.items()
          for m,p,g,branch in product((120,220),(0,90),(.1,1.) if load else (0.,),(68.,100.,150.))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(run,jobs))
    (SIM/'ht-muted-restart.json').write_text(json.dumps(dict(checkpoint='CB-268',model_sha256=SHA,
        early_fast_Arms=.4275,late_fast_Arms=.4725,results=results,hardware_verified=False),indent=1)+'\n')
