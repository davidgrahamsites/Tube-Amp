"""Decide each contact command from the preceding full mains cycle of rectifier-to-bank voltage."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json

from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import SHA, read_model

SIM = AMP/'simulation'
LIMITS_V = (120.,50.)


def run(job):
    name, load, voltage, scale, phase, corner, model = job
    start = 3. if load else 0.
    restart = dict(lost_s=2.,restore_s=start,load_ohm=load) if load else None
    step = (1.506,180.*(1+corner*.01))
    case = (voltage,phase,680.*(1+corner*.01),3.006,'timed')
    settings = dict(end=start+3.4,bank_factor=1+corner*.2,film_factor=1+corner*.1,restart=restart,
                    guard_model=model,contact_ohm=.5,line_scale=scale)
    reference = simulate(case,**settings,stages=[step],contact_duty=True)
    readings = [c['command_peak_V'] for c in reference['contact_duty']]
    row = dict(profile=name,line_scale=scale,paired_corner=corner,unrestricted=reference,
               command_peak_V=readings)
    # A healthy case must pass the low threshold. A fault must also be detected at the high threshold.
    for label,gain in [('low',.95),('high',1.05)]:
        index = next((i for i,(v,limit) in enumerate(zip(readings,LIMITS_V)) if v>limit*gain),None)
        row[label+'_threshold_block']=index
    index = row['high_threshold_block']
    if index is not None:
        failed_at = (1.5,3.)[index]
        row['guarded'] = simulate((*case[:-1],'open'),**settings,stages=[step] if index==1 else [],
                                  cut_s=start+failed_at+.020)
    return row


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    profiles={'cold_unloaded':None,**loads}
    jobs=[(name,load,m,line,p,c,model) for name,load in profiles.items()
          for m,line,p,c in product((120,220),(.9,1.1),(0,90),(-1,1))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(run,jobs))
    (SIM/'ht-voltage-permit.json').write_text(json.dumps(dict(checkpoint='CB-270',model_sha256=SHA,
        limits_V=LIMITS_V,threshold_tolerance=.05,primary_delay_s=.020,
        results=results,hardware_verified=False),indent=1)+'\n')
