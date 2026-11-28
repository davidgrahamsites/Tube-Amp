"""CB-023. Measure the mute transition after both charged bridges have passed a note."""
from functools import partial
from itertools import product
import json
import multiprocessing
import sys

from burst_memory import burst
from low_cap_charger import receiver
from vendor_bridge import DIODE_SHA
from sic_shunt import MODEL_SHA
import fixed_gain as gain


def run(spec):
    sic, diode, amplitude, quiet, bias = spec
    fixture = partial(receiver, diode, 390, (10,10), bias_a=bias[0], bias_b=bias[1],
                      second_diode=(45,50,.8))
    row = burst((sic, amplitude, quiet, None, False, -10, 1), fixture, 'plus18')
    return dict(row, bias_A_V=bias[0], bias_B_V=bias[1])


if __name__=='__main__':
    cases=[(*sys.argv[1:3],a,d,b) for (a,d),b in product(
        ((0,100),(13.5,100),(135,100),(135,1000),(135,10000)),((2,2),(0,2),(2,0)))]
    with multiprocessing.get_context('spawn').Pool(3,maxtasksperchild=1) as pool:
        rows=pool.map(run,cases,chunksize=1)
    (gain.MODULE/'results/charger-burst.json').write_text(json.dumps(dict(
        terminal_pF=390,charger_pF_each=10,diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,rows=rows),
        indent=1,default=float)+'\n')
