"""CB-060. Search the crossed long-harness / low-contact peak alongside the hot trough."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

from four_resistor_receiver import band,FEEDBACK,LIMITS
import four_resistor_receiver as four
import receiver_tolerances as receiver


def run(job):
    sic,diode,parts,fixture,direction,caps=job
    h,c,hot=fixture
    # Each limiting polarity gets the winding, feedback and drive resistance extreme.
    args=(sic,diode,h,c,hot,(direction,)*2,caps,(direction,)*2,
          (.1,.1) if hot else (20,20),2.16 if hot else 2.04)
    with patch.object(four,'CAPS',parts):
        result=band((args,LIMITS[0 if direction==1 else 1]))
    return dict(result,parts_pF=parts)


if __name__=='__main__':
    parts=list(product((470,560,620,680),(82,150,220),(82,100,120),(680,)))
    probes=[((500,150,True),-1,(1,1,1,1)),((0,30,False),1,(-1,-1,1,1)),
            ((0,30,False),1,(-1,-1,-1,-1)),((500,30,False),1,(-1,-1,-1,-1)),
            ((500,30,False),1,(-1,-1,1,1)),((0,150,False),-1,(1,1,1,1))]
    jobs=[(*sys.argv[1:3],p,*probe) for p,probe in product(parts,probes)]
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=18) as pool:
        rows=pool.map(run,jobs,chunksize=3)
    (receiver.gain.MODULE/'results/crossed-filter-search.json').write_text(json.dumps(dict(feedback_ohm=FEEDBACK,rows=rows),separators=(',',':'))+'\n')
