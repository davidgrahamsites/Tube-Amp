"""CB-053. Measure receiver sensitivity to drive resistance and feedback setting."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

import receiver_tolerances as receiver


def trial(job):
    sic,diode,resistance,feedback,hot,cap_signs=job
    direction=-1 if hot else 1
    original=receiver.configure
    def build(deck,windings,caps,ratios):
        deck=original(deck,windings,caps,ratios)
        deck=receiver.component(deck,'RISO',resistance)
        return receiver.component(deck,'RLOW2',feedback*(1+direction*.001))
    args=(sic,diode,500 if hot else 0,150 if hot else 30,hot,(direction,)*2,
          cap_signs,(direction,)*2,(.1,.1) if hot else (20,20),2.16 if hot else 2.04)
    with patch.object(receiver,'configure',build):
        row=receiver.band(args)
    return dict(row,RISO_ohm=resistance,feedback_ohm=feedback)


if __name__=='__main__':
    jobs=((sys.argv[1],sys.argv[2],ohm,feedback,hot,signs)
          for ohm,feedback,hot in product((2700,2850,2940,2970,3000,3030,3060,3150),(38500,39100), (True,False))
          for signs in (((1,1,1,1),) if hot else ((-1,-1,-1,-1),(-1,-1,1,1))))
    with multiprocessing.get_context('spawn').Pool(4,maxtasksperchild=8) as pool:
        rows=pool.map(trial,jobs,chunksize=1)
    (receiver.gain.MODULE/'results/isolation-resistance.json').write_text(json.dumps(dict(rows=rows),indent=1)+'\n')
