"""CB-025. Compare bridge discharge time and audio distortion on the same resistor."""
from itertools import product
import json
import multiprocessing
import sys

from discharge_paths import check
from sic_shunt import MODEL_SHA
from vendor_bridge import DIODE_SHA
import fixed_gain as gain


def cases(sic,diode):
    for bleed,cap in product((3300,4700,6800,10000,15000),(390,470,560)):
        yield sic,diode,'burst',bleed,0,0,(135,100,(2,2)),cap
        for v in (13.5,42.7,135):
            yield sic,diode,'audio',bleed,0,0,('tone',v,False,2,2,None,0,False),cap
        yield sic,diode,'audio',bleed,0,0,('tone',135,True,2,2,None,0,False),cap


if __name__=='__main__':
    with multiprocessing.get_context('spawn').Pool(4,maxtasksperchild=1) as pool:
        rows=pool.map(check,cases(*sys.argv[1:3]),chunksize=1)
    (gain.MODULE/'results/bridge-settling.json').write_text(json.dumps(dict(
        diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,rows=rows),indent=1,default=float)+'\n')
