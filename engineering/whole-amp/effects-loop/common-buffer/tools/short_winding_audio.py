"""CB-065. Exercise the 120 pF short-winding candidate at seven audio levels and after silence."""
import json
import multiprocessing
import sys
from unittest.mock import patch
import four_resistor_receiver as four
from four_resistor_receiver import LIMITS
from winding_centering import specification,original,receiver
from regulated_island import cases
from winding_event_check import run
from receiver_tolerances import gain


if __name__=='__main__':
    pair=('395','825')
    parts=(470,82,120,38250)
    if len(sys.argv)>3:
        spec=specification(pair)
        with patch.object(original,'SPEC',spec),patch.object(receiver,'COILS',tuple(x['L'] for x in spec['coils'])), \
             patch.object(four,'CAPS',(*parts[:3],680)):
            rows=four.faults(*sys.argv[1:4])
        dest=gain.MODULE/'results/short-winding-regulator.json'
        dest.write_text(json.dumps(dict(windings=pair,parts=parts,rows=rows),indent=1,default=float)+'\n')
        sys.exit(0)
    jobs=[]
    for barriers,spec in cases(*sys.argv[1:3]):
        if spec[2] not in ('audio','burst'):
            continue
        for sign in (-1,1):
            adjusted=(*spec[:4],680*(1+sign*.013),*spec[5:])
            # Heavy cable/low gain and minimum resistance/light cable are the
            # named full-level fixtures. Both drive endpoints are tested after silence.
            ends=LIMITS if spec[2]=='burst' else (LIMITS[1 if spec[-1][2] else 0],)
            jobs.extend(((barriers,adjusted),pair,parts,sign,r) for r in ends)
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=4) as pool:
        rows=pool.map(run,jobs,chunksize=1)
    (gain.MODULE/'results/short-winding-audio.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
