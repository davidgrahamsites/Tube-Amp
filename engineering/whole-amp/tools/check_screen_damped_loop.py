"""Check the reduced-impedance screen feedback divider and a damped output capacitor."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path

from check_screen_feedback_loop import AVG_SHA, RESULT, check, reference_model


def trial(job, model, *, damping_nominal=22, emitter_nominal=0, points=240):
    raw, load, vt, beta, corner, gate_scale, stray=job
    rc=2200*(1+.01*corner)
    cf=22e-9*(1+.10*corner)
    bypass=1e-6*(1+.2*corner)
    co=100e-9*(1+.1*corner)
    damping=damping_nominal*(1+.01*corner)
    emitter=emitter_nominal*(1+.01*corner)
    adds=f'Cbase base 0 {bypass}\nClocal cath nlocal {cf}\nRlocal nlocal fb {rc}\nCstray fb 0 {stray}p'
    row=check(model,raw,load,vt,beta,None,0,co,adds,gate_scale,.1,damping,points=points,emitter_ohm=emitter)
    margins=[(x['phase_margin_deg']+180)%360-180 for x in row['crossings']]
    row.update(component_corner=corner,stray_pF=stray,cap_damping_ohm=damping,local_R_ohm=rc,
               local_C_F=cf,base_C_F=bypass,emitter_ohm=emitter,principal_margins_deg=margins,
               accepted=bool(len(margins)==1 and margins[0]>=45 and row['end_gain_dB']<0))
    return row


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('model',type=Path)
    model=reference_model(p.parse_args().model,AVG_SHA)
    jobs=product((385.,426.4,471.4),(.00123,.028,.083),(2.5,4.5),(10,80),
                 (-1,1),(.5,1.,2.),(5.,20.))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(trial,model=model),jobs,chunksize=4))
    assert all(r['dc_difference_V']<.05 and r['reference_A']>.001 for r in rows)
    RESULT.with_name('screen-damped-loop.json').write_text(json.dumps(dict(checkpoint='CB-303',
        hardware_verified=False,reference='TL431LI',model_sha256=AVG_SHA,upper_arm_ohm=149700,
        lower_arm_ohm=1004.99,points_per_decade=240,first_Hz=1,last_Hz=1e7,rows=rows),indent=1)+'\n')
