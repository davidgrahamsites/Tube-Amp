"""CB-042. Change the symmetric PLAY pedestal and check the regulated charger coupling."""
from contextlib import contextmanager
from itertools import product
from pathlib import Path
import json
import multiprocessing
import re
import sys
from unittest.mock import patch

from regulated_island import cases, run
from charge_ready import gain


@contextmanager
def pedestal(top_k,arm_k):
    original=gain._load
    def load(deck):
        for parts,old,new in (('hi|lo',150,top_k),('pa|na',39,arm_k)):
            pattern=rf'(?m)^(R(?:{parts})18(?:B20)? \S+ \S+) {old}k$'
            deck,count=re.subn(pattern,lambda m:f'{m[1]} {new}k',deck)
            assert count==4
        original(deck)
    with patch.object(gain,'_load',load):
        yield


def trial(spec):
    job,top,arm=spec
    with pedestal(top,arm):
        return dict(run(job),pedestal_top_kohm=top,pedestal_arm_kohm=arm)


if __name__=='__main__':
    configurations=((100,39),(200,39),(150,18),(150,68),(82,18),(220,68))
    jobs=[(job,top,arm) for job in cases(*sys.argv[1:3]) if job[0]==(20,20)
          and job[1][2]=='audio' and not job[1][-1][2] and job[1][-1][1] in (22,42.7,85,135)
          for top,arm in configurations]
    with multiprocessing.get_context('spawn').Pool(4,maxtasksperchild=1) as pool:
        rows=pool.map(trial,jobs,chunksize=1)
    (gain.MODULE/'results/bridge-pedestal.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
