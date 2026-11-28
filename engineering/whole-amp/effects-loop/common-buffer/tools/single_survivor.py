"""CB-026. Remove the charger from a finite surviving bridge with the other bias shorted."""
from functools import partial
from itertools import product
import json
import multiprocessing
import sys

import fixed_gain as gain
from bridge_reservoir import trial
from discharge_paths import paths
from sic_shunt import MODEL_SHA
from vendor_bridge import DIODE_SHA


def run(spec):
    sic,diode,ohm,sign,phase=spec
    # CB-019 substitutes its finite bank for A's source. B remains shorted throughout.
    pair=partial(paths,diode,10000,0,bias_a=1.8,bias_b=0,second_diode=(45,50,.8),terminal_pF=470)
    row=trial((sic,1,8,.25,sign,phase,1,2.),shunt_context=pair,storage_resistance=ohm)
    return dict(row,branch_added_R_ohm=ohm)


if __name__=='__main__':
    jobs=[(*sys.argv[1:3],r,s,p) for r,s,p in product((.15,.47),(-1,1),(90,270))]
    with multiprocessing.get_context('spawn').Pool(4,maxtasksperchild=1) as pool:
        rows=pool.map(run,jobs,chunksize=1)
    (gain.MODULE/'results/single-survivor.json').write_text(json.dumps(dict(
        shorted_bias='B',surviving_bank='A',terminal_pF=470,bleed_Mohm=10,
        diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,rows=rows),indent=1,default=float)+'\n')
