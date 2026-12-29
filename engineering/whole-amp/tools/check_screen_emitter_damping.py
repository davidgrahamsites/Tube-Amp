"""Retest screen-loop sensitivity with emitter degeneration and a series-damped output capacitor."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path

from check_screen_damped_loop import AVG_SHA, RESULT, reference_model, trial


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('model',type=Path)
    model=reference_model(p.parse_args().model,AVG_SHA)
    base=list(product((385.,426.4,471.4),(.00123,.028,.083),(2.5,4.5),(10,80),
                      (-1,1),(.5,1.,2.),(5.,20.)))
    sweep=[(v,i,3.5,30,0,1.,12.5) for v,i in
           product(range(382,482,3),(.00123,.003,.010,.028,.0574,.083))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        run=partial(trial,model=model,damping_nominal=47,emitter_nominal=100)
        rows=list(pool.map(run,base+sweep,chunksize=4))
        # Refine the weakest phase and highest sensitivity of each matrix.
        selected=set()
        for indices in (range(len(base)),range(len(base),len(rows))):
            selected.add(min(indices,key=lambda j:min(rows[j]['principal_margins_deg'],default=-180)))
            selected.add(max(indices,key=lambda j:rows[j]['max_sensitivity_dB']))
        refined=list(pool.map(partial(run,points=960),[(base+sweep)[j] for j in sorted(selected)]))
    assert all(r['reference_A']>.001 and r['dc_difference_V']<.05 for r in rows+refined)
    RESULT.with_name('screen-emitter-damping.json').write_text(json.dumps(dict(
        checkpoint='CB-304',hardware_verified=False,reference='TL431LI',model_sha256=AVG_SHA,
        corner_count=len(base),interior_count=len(sweep),points_per_decade=240,
        refined_points_per_decade=960,refined_indices=sorted(selected),refinements=refined,
        rows=rows),indent=1)+'\n')
