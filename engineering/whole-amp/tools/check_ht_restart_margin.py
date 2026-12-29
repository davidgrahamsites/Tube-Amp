"""Select a staged bypass by worst one-cycle winding current and replay its restart envelope."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json

from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import SHA, read_model

SIM = AMP/'simulation'


def run(job):
    branches, name, load, nominal, phase, gap, model = job
    stages = tuple(zip((1.,2.),branches))
    start = 0. if load is None else 2.+gap
    restart = None if load is None else dict(lost_s=2., restore_s=start, load_ohm=load)
    row = simulate((nominal,phase,680.,3.,'timed'),end=start+3.4,bank_factor=1.2,film_factor=1.1,
                   restart=restart,stages=stages,guard_model=model)
    return dict(branch_ohm=branches,profile=name,outage_s=gap,**row)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model = read_model(parser.parse_args().model)
    loads = json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    # Preferred resistor values. Test the heavier load at both frequencies and switching phases.
    options = list(product((220.,270.,330.),(62.,75.,91.)))
    trials = [(branches,'playing_load',loads['playing_load'],nominal,phase,1.,model)
              for branches,nominal,phase in product(options,(120,220),(0,90))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        sweep = list(pool.map(run,trials))
        scores = [(max(r['max_1cycle_A'] for r in sweep if r['branch_ohm']==branch),branch)
                  for branch in options]
        _, best = min(scores)
        controls = [(best,name,load,nominal,phase,gap,model) for name,load in loads.items()
                    for nominal,phase,gap in product((120,220),(0,45,90,270),(.1,1.))]
        controls.extend((best,'cold_unloaded',None,m,p,0.,model)
                        for m,p in product((120,220),(0,45,90,270)))
        replay = list(pool.map(run,controls))
    (SIM/'ht-restart-margin.json').write_text(json.dumps(dict(checkpoint='CB-266',model_sha256=SHA,
        early_fast_Arms=.4275,selected_parallel_ohm=best,sweep=sweep,replay=replay,
        hardware_verified=False),indent=1)+'\n')
