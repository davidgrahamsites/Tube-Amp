"""Compare stepped and single-contact bypass with the CB-264 warm rail loads."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import SHA, read_model

SIM=AMP/'simulation'
STAGES=((1.,200.),(2.,51.))


def check(job):
    name,load,nominal,phase,gap,model=job
    restart=None
    end=3.4
    if load is not None:
        restored=2.+gap
        restart=dict(lost_s=2.,restore_s=restored,load_ohm=load)
        end+=restored
    row=simulate((nominal,phase,680.,3.,'timed'),end=end,bank_factor=1.2,film_factor=1.1,
                 restart=restart,stages=STAGES,guard_model=model)
    return dict(profile=name,outage_s=gap,**row)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    jobs=[(name,load,nominal,phase,gap,model) for name,load in loads.items()
          for nominal,phase,gap in product((120,220),(0,90),(.1,1.))]
    jobs.extend(('cold_unloaded',None,m,p,0.,model) for m,p in product((120,220),(0,90)))
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(check,jobs))
    (SIM/'ht-staged-restart.json').write_text(json.dumps(dict(checkpoint='CB-265',model_sha256=SHA,
        staged_shunts_s_ohm=STAGES,fast_early_Arms=.4275,results=results,hardware_verified=False),indent=1)+'\n')
