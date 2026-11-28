"""CB-063. Check the actual shorter windings during loaded tones and mute transitions."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

import four_resistor_receiver as four
from filter_faults import trial
from winding_centering import specification,original,receiver
from regulated_island import cases

CHOICES=[(('395','825'),(470,82,100,38220)),(('475','825'),(470,82,82,37430)),
         (('395','106'),(560,82,82,37200))]


def run(job):
    args,pair,parts,sign,r=job
    saved=receiver.gain._load
    def load(deck):
        saved(receiver.component(deck,'RISO',r))
    with patch.object(original,'SPEC',specification(pair)),patch.object(receiver.gain,'_load',load):
        row=trial((args,parts,sign))
    return dict(row,windings=pair,RISO_ohm=r)


if __name__=='__main__':
    jobs=[]
    for barriers,spec in cases(*sys.argv[1:3]):
        kind,t,d=spec[2],spec[3],spec[-1]
        if barriers!=(20,20):
            continue
        keep=(kind=='audio' and d[1] in (42.7,135) or kind=='finite' and t==-25 and d[1]==90
              or kind=='burst' and d[2:] in ((0,2.16),(2.16,0)) or kind=='charged' and d[:3]==('B','quiet',-1))
        if not keep:
            continue
        for (pair,parts),sign in product(CHOICES,(-1,1)):
            r=four.LIMITS[1] if kind=='burst' or (kind=='audio' and d[2]) else four.LIMITS[0]
            adjusted=(*spec[:4],680*(1+sign*.013),*spec[5:])
            jobs.append(((barriers,adjusted),pair,parts,sign,r))
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=4) as pool:
        rows=pool.map(run,jobs,chunksize=1)
    (receiver.gain.MODULE/'results/winding-event-check.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
