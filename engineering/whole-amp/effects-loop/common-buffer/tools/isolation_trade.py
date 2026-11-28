"""CB-054. Run gain and protection on the same lower-resistance output network."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

from filter_faults import trial as transient
from isolation_resistance import trial as band
from receiver_tolerances import component,gain
from regulated_island import cases

RESISTANCE=4*681
FEEDBACK=37400


def switched(job):
    (barriers,spec),sign,resistance=job
    original=gain._load
    def build(net):
        original(component(net,'RISO',resistance))
    with patch.object(gain,'_load',build):
        row=transient(((barriers,spec),(560,150,82,FEEDBACK),sign))
    return dict(row,RISO_ohm=resistance)


if __name__=='__main__':
    sic,diode=sys.argv[1:3]
    endpoints=(RESISTANCE*.985,RESISTANCE*1.015)
    jobs=[(sic,diode,r,FEEDBACK,hot,signs) for r,hot,signs in product(endpoints,(True,False),product((-1,1),repeat=4))]
    switches=[]
    for barriers,spec in cases(sic,diode):
        if barriers!=(20,20):
            continue
        kind,t,data=spec[2],spec[3],spec[-1]
        if kind=='audio' and data[1] not in (42.7,135):
            continue
        if kind=='finite' and (t!=-25 or data[1]!=90):
            continue
        if kind=='charged' and (data[0]!='B' or data[2]!=-1):
            continue
        for r,sign in product(endpoints,(-1,1)):
            adjusted=(*spec[:4],680*(1+sign*.013),*spec[5:])
            switches.append(((barriers,adjusted),sign,r))
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=6) as pool:
        steady=pool.map(band,jobs,chunksize=1)
        events=pool.map(switched,switches,chunksize=1)
    (gain.MODULE/'results/isolation-trade.json').write_text(json.dumps(dict(band=steady,switched=events),indent=1,default=float)+'\n')
