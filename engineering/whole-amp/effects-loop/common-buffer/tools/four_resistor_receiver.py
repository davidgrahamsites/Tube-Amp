"""CB-057. Carry the retuned four-resistor network through the component and regulator corners."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
import multiprocessing
from pathlib import Path
import sys
from unittest.mock import patch

from integrated_charger import LIB_SHA,signal,simulate
from isolation_trade import RESISTANCE
import receiver_tolerances as receiver

FEEDBACK=37200
CAPS=(560,150,100,680)
LIMITS=(RESISTANCE*.985,RESISTANCE*1.015)


def band(job):
    args,resistance=job
    configure=receiver.configure
    def components(deck,windings,caps,ratios):
        deck=configure(deck,windings,caps,ratios)
        deck=receiver.component(deck,'RISO',resistance)
        return receiver.component(deck,'RLOW2',FEEDBACK*(1+.001*ratios[0]))
    with patch.object(receiver,'CAPS',CAPS),patch.object(receiver,'configure',components):
        return dict(receiver.band(args),RISO_ohm=resistance)


def faults(sic,diode,model):
    assert sha256(Path(model).read_bytes()).hexdigest()==LIB_SHA
    jobs=[]
    for t,polarity,phase,sign,r in product((-25,85),(-1,1),(90,270),(-1,1),LIMITS):
        cap=680*(1+sign*.013)
        deck=signal(sic,diode,t,cap,polarity,phase,charger_pf=(20,20))
        with patch.object(receiver,'CAPS',CAPS):
            deck=receiver.configure(deck,(-1,-1),(sign,)*4)
        deck=receiver.component(deck,'RISO',r)
        jobs.extend(((mode,t,cap,polarity,phase,deck),r) for mode in ('full','depleted'))
    def run(job):
        args,r=job
        return dict(simulate(args,model=model),RISO_ohm=r)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(run,jobs))


if __name__=='__main__':
    mode,sic,diode=sys.argv[1:4]
    if mode=='faults':
        rows=faults(sic,diode,sys.argv[4])
    elif mode=='band':
        signs=(-1,1)
        jobs=(((sic,diode,h,c,hot,l,caps,fb,(.1,.1) if hot else (20,20),2.16 if hot else 2.04),r)
              for h,c,hot,l,caps,fb,r in product((0,500),(30,150),(False,True),product(signs,repeat=2),
                        product(signs,repeat=4),product(signs,repeat=2),LIMITS))
        with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=24) as pool:
            rows=pool.map(band,jobs,chunksize=4)
    else:
        raise ValueError(mode)
    dest=receiver.gain.MODULE/'results'/f'four-resistor-{mode}.json'
    dest.write_text(json.dumps(dict(Rfeedback_ohm=FEEDBACK,caps_pF=CAPS,rows=rows),separators=(',',':'))+'\n')
