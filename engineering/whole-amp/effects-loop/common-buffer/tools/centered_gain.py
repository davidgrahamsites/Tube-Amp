"""CB-070. Confirm 18.2k + 20k feedback at all independent endpoints and between cable endpoints."""
from itertools import product
import json
import multiprocessing
import sys
from winding_witness import band
from four_resistor_receiver import LIMITS
from receiver_tolerances import gain

PAIR=('395','825')
PARTS=(470,82,120,38200)


def job(models,h,c,hot,l,caps,div,r,barriers):
    args=(*models,h,c,hot,l,caps,div,barriers,2.16 if hot else 2.04)
    return args,PAIR,PARTS,r


if __name__=='__main__':
    models=sys.argv[1:3]
    signs=(-1,1)
    all_parts=[job(models,h,c,t,l,cap,div,r,(.1,.1) if t else (20,20)) for h,c,t,l,cap,div,r in
        product((0,500),(30,150),(False,True),product(signs,repeat=2),product(signs,repeat=4),
                product(signs,repeat=2),LIMITS)]
    interior=[job(models,h,c,t,(s,s),caps,(s,s),LIMITS[0 if s==1 else 1],(.1,.1) if t else (20,20))
        for h,c,t,s,caps in product(range(0,501,50),(30,50,70,90,110,130,150),(False,True),signs,
                                   ((1,1,1,1),(-1,-1,-1,-1),(-1,-1,1,1)))]
    peak=[job(models,h,30,t,(1,1),caps,(1,1),LIMITS[0],barrier) for h,t,caps,barrier in
          product(range(150,301,5),(False,True),product(signs,repeat=4),((20,20),(.1,.1)))]
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=32) as pool:
        result={name:pool.map(band,group,chunksize=4) for name,group in
                [('corners',all_parts),('interior',interior),('peak',peak)]}
    (gain.MODULE/'results/centered-gain.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
