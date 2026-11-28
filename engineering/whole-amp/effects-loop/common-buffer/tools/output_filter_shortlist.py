"""CB-055. Compare nearby feedback and mixer capacitor values on the four-resistor drive."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

import isolation_trade as drive
import receiver_tolerances as receiver
from regulated_island import cases


def tone_or_fault(job):
    packed,sign,resistance,feedback,local=job
    original=receiver.gain._load
    def load(deck):
        original(receiver.component(deck,'RISO',resistance))
    with patch.object(receiver.gain,'_load',load):
        row=drive.transient((packed,(560,150,local,feedback),sign))
    return dict(row,RISO_ohm=resistance)


def sweep(job):
    args,local=job
    with patch.object(receiver,'CAPS',(560,150,local,680)):
        return dict(drive.band(args),local_pF=local)


if __name__=='__main__':
    sic,diode=sys.argv[1:3]
    resistors=(drive.RESISTANCE*.985,drive.RESISTANCE*1.015)
    variants=((37200,91),(37200,100),(37300,110),(37400,120))
    jobs=[((sic,diode,r,fb,hot,caps),local) for r,(fb,local),hot,caps in
          product(resistors,variants,(True,False),product((-1,1),repeat=4))]
    switched=[]
    for barriers,spec in cases(sic,diode):
        kind,t,data=spec[2],spec[3],spec[-1]
        keep=(kind=='audio' and data[1]==42.7 and not data[2] or
              kind=='finite' and t==-25 and data==(-1,90) or
              kind=='burst' and data[2:] in ((0,2.16),(2.16,0)))
        if barriers!=(20,20) or not keep:
            continue
        for (fb,local),sign in product(variants,(-1,1)):
            r=resistors[1] if kind=='burst' else resistors[0]
            adjusted=(*spec[:4],680*(1+sign*.013),*spec[5:])
            switched.append(((barriers,adjusted),sign,r,fb,local))
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=5) as pool:
        bands=pool.map(sweep,jobs,chunksize=3)
        events=pool.map(tone_or_fault,switched,chunksize=1)
    (receiver.gain.MODULE/'results/output-filter-shortlist.json').write_text(json.dumps(dict(band=bands,switched=events),indent=1,default=float)+'\n')
