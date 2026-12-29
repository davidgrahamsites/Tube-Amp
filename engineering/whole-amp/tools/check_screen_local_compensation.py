"""Check local cathode compensation including tolerance and MOSFET capacitance sensitivity."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path

from check_screen_feedback_loop import AVG_SHA, RESULT, check, reference_model


def case(job, model):
    raw, amps, vt, beta, corner, scale=job
    c=22e-9*(1+.10*corner)
    r=10000*(1+.01*corner)
    base=1e-6*(1+.20*corner)
    extra=f'Cbase base 0 {base}\nClocal cath localfb {c}\nRlocal localfb fb {r}'
    row=check(model,raw,amps,vt,beta,None,0,f'{100e-9*(1+.10*corner)}',extra,scale)
    margins=[(x['phase_margin_deg']+180)%360-180 for x in row['crossings']]
    row.update(local_R_ohm=r,local_C_F=c,base_C_F=base,component_corner=corner,
        single_crossing_ge45=bool(len(margins)==1 and margins[0]>=45),
        principal_margins_deg=margins)
    return row


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('model',type=Path)
    model=reference_model(p.parse_args().model,AVG_SHA)
    jobs=product((385.,426.4,471.4),(.00123,.028,.083),(2.5,4.5),(10,80),(-1,1),(.5,1.,2.))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(case,model=model),jobs,chunksize=3))
    assert all(r['dc_difference_V']<.05 and r['reference_A']>.001 for r in rows)
    RESULT.with_name('screen-local-compensation.json').write_text(json.dumps(dict(
        checkpoint='CB-302',hardware_verified=False,reference='TL431LI',model_sha256=AVG_SHA,
        first_Hz=1,last_Hz=1e7,rows=rows),indent=1)+'\n')
