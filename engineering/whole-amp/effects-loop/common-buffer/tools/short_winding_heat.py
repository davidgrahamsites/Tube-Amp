"""CB-067. Recompute PA and resistor heat on the 3.9/8.2 mH, 120 pF board candidate."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

from four_resistor_receiver import LIMITS
from output_resistor_heat import run
from output_thermal_budget import cooling,resistors,RESULTS
from winding_centering import specification,original


def heat(job):
    with patch.object(original,'SPEC',specification(('395','825'))):
        return run(job,input_caps=(470,82))


if __name__=='__main__':
    jobs=product([sys.argv[1]],[sys.argv[2]],LIMITS,[38250],[120],('loaded','port','mixer'),
                 (300,310,320),(20,1000,20000))
    with multiprocessing.get_context('spawn').Pool(3,maxtasksperchild=1) as pool:
        rows=pool.map(heat,jobs,chunksize=1)
    data=dict(windings=['395','825'],filter_pF=[470,82,120,680],rows=rows,
              cooling=cooling(rows),resistors=resistors(rows))
    (RESULTS/'short-winding-heat.json').write_text(json.dumps(data,indent=1,default=float)+'\n')
