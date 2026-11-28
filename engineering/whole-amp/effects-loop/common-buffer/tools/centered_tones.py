"""CB-071. Switch the exact 38.2 kΩ feedback into endpoint and interior full-level tone tests."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch
from centered_gain import PAIR,PARTS
from four_resistor_receiver import LIMITS
from receiver_tolerances import component,gain
from winding_event_check import run


def tone(job):
    task,harness,contact=job
    previous=gain._load
    def load(deck):
        deck=component(deck,'CHAR6',f'{max(harness,.001)}p')
        for name in ('CNC1','CNC2'):
            deck=component(deck,name,f'{contact}p')
        previous(deck)
    with patch.object(gain,'_load',load):
        row=run(task)
    return dict(row,harness_pF=harness,contact_pF=contact)


if __name__=='__main__':
    jobs=[]
    for hot,h,c,sign,v,barrier in product((False,True),(0,200,500),(30,150),(-1,1),(42.7,135),((.1,.1),(20,20))):
        spec=(*sys.argv[1:3],'audio',None,680*(1+.013*sign),4559,('tone',v,hot,2.16,2.16,None,0,False))
        # Low resistor / high divider and high resistor / low divider challenge opposing gain errors.
        jobs.append((((barrier,spec),PAIR,PARTS,sign,LIMITS[0 if sign==-1 else 1]),h,c))
    with multiprocessing.get_context('spawn').Pool(4,maxtasksperchild=3) as pool:
        rows=pool.map(tone,jobs,chunksize=1)
    (gain.MODULE/'results/centered-tones.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
