"""CB-043. Test a series RC branch across the last 10 mH winding."""
from contextlib import contextmanager
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

from charge_ready import gain
from regulated_island import cases, run


@contextmanager
def damper(resistance, capacitance):
    original=gain._load

    def load(deck):
        # Read the terminal names of the parallel winding-capacitance element.
        line=next(line for line in deck.splitlines() if line.lower().startswith('cwl8b '))
        source,end=line.split()[1:3]
        network=f'\nRdamper43 {source} damper43 {resistance}\nCdamper43 damper43 {end} {capacitance}p\n'
        original(deck.rsplit('\n.end',1)[0]+network+'.end')

    with patch.object(gain,'_load',load):
        yield


def trial(spec):
    job,r,c=spec
    with damper(r,c):
        return dict(run(job),damper_ohm=r,damper_pF=c)


if __name__=='__main__':
    jobs=[(job,r,c) for job in cases(*sys.argv[1:3]) if job[0]==(20,20) and job[1][2]=='audio'
          and job[1][-1][1]==42.7 for r,c in product((1500,4700,10000),(100,330,680))]
    output='winding-damper'
    if '--qualify' in sys.argv:
        output='winding-damper-loaded'
        jobs=[(job,10000,680) for job in cases(*sys.argv[1:3])]
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=1) as pool:
        rows=pool.map(trial,jobs,chunksize=1)
    (gain.MODULE/'results'/f'{output}.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
