"""CB-069. Scan the interior of the load envelope where the two winding resonances can peak."""
from itertools import product
import json
import multiprocessing
import sys
from winding_witness import band
from four_resistor_receiver import LIMITS
from receiver_tolerances import gain


if __name__=='__main__':
    pair=('395','825')
    parts=(470,82,120,38250)
    jobs=[]
    for h,c,hot,side,caps in product(range(0,501,50),(30,50,70,90,110,130,150),(False,True),(-1,1),
                               ((1,1,1,1),(-1,-1,-1,-1),(-1,-1,1,1))):
        args=(*sys.argv[1:3],h,c,hot,(side,side),caps,(side,side),
              (.1,.1) if hot else (20,20),2.16 if hot else 2.04)
        jobs.append((args,pair,parts,LIMITS[0 if side==1 else 1]))
    with multiprocessing.get_context('spawn').Pool(4,maxtasksperchild=20) as pool:
        rows=pool.map(band,jobs,chunksize=4)
    (gain.MODULE/'results/intermediate-harness.json').write_text(json.dumps(dict(rows=rows),separators=(',',':'))+'\n')
