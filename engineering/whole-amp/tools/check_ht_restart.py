"""Reapply high mains with partially discharged banks and warm equivalent rail loads."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from itertools import product

from check_ht_precharge import AMP, simulate
from check_main_winding_supply import BANK_OVERHEAD_A
from check_screen_start_clamp import SHA, read_model

SIM = AMP/'simulation'


def load_profile(row, preamp, pa):
    final = row['simulation']['final']
    def resistance(rail, current):
        return final['b_'+rail]['mean']/current
    plate, screen = (sum(final[side][key] for side in ('a','b'))/1000
                     for key in ('plate_mA','screen_mA'))
    return dict(main=resistance('main',plate+pa+BANK_OVERHEAD_A),
                screen=resistance('screen',screen),pre=resistance('pre',preamp))


def run(job):
    name, load, mains, phase, outage, state, model = job
    restored = 2.+outage
    result = simulate((mains,phase,680.,3.,state),end=restored+3.4,bank_factor=1.2,film_factor=1.1,
                      guard_model=model,restart=dict(lost_s=2.,restore_s=restored,load_ohm=load))
    return dict(profile=name,outage_s=outage,**result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    warm=json.loads((SIM/'screen-clamp-playing.json').read_text())['rows']
    rails=json.loads((SIM/'audio-rail-currents.json').read_text())['rows']
    profiles={}
    for name,case,audio in [('muted_idle','220_0.00_fitted',0),('playing_load','120_8.82_fitted',1)]:
        row=next(r for r in warm if r['case']==case)
        c=rails[audio]['currents']
        profiles[name]=load_profile(row,c['pre']['mean_A'],c['pa']['mean_A'])
    jobs=[(name,load,mains,phase,gap,state,model) for name,load in profiles.items()
          for mains,phase,gap,state in product((120,220),(0,90),(.1,1.),('timed','open'))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(run,jobs))
    (SIM/'ht-warm-restart.json').write_text(json.dumps(dict(checkpoint='CB-264',profiles_ohm=profiles,
        model_sha256=SHA,early_fast_Arms=.45*.95,load_sources=['screen-clamp-playing.json','audio-rail-currents.json'],
        assumption='Linear warm rail loads, hot copper, warm 6.3 V heater equivalent; separate 5 V winding unloaded. Primary and bypass open at loss. No magnetic saturation or bias-dependent valve conduction.',
        results=results,hardware_verified=False),indent=1)+'\n')
