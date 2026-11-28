"""CB-049. Test two passing filter choices under real tone and protection transients."""
from itertools import product
from unittest.mock import patch
import json
import multiprocessing
import re
import sys
from charge_ready import gain
from regulated_island import run,cases


def trial(job):
    (caps,spec),values,sign=job
    entry,mid,local,feedback=values
    original=gain._load
    def circuit(net):
        for name,value in (('CENTRY8',entry),('CMID8',mid),('CLOCAL8',local)):
            net,n=re.subn(rf'(?m)^({name} \S+ \S+) \S+$',lambda m:f'{m[1]} {value*(1+sign*.013)}p',net)
            assert n==1
        if spec[2]=='audio':
            for name,value,order in (('RLOW2',feedback,1),('RLOW1',10000,-1),('RF1',24000,1),('RF2',24000,1),('RG',2000,-1)):
                net,n=re.subn(rf'(?m)^({name} \S+ \S+) \S+$',lambda m:f'{m[1]} {value*(1-sign*.001*order)}',net)
                assert n==1
        original(net)
    with patch.object(gain,'_load',circuit):
        return dict(run((caps,spec)),filter_components=values,cap_corner_sign=sign)


if __name__=='__main__':
    jobs=[]
    for caps,spec in cases(*sys.argv[1:3]):
        if caps!=(20,20):
            continue
        kind,t,data=spec[2],spec[3],spec[-1]
        if kind=='audio' and data[1] not in (42.7,85,135):
            continue
        if kind=='finite' and (t!=-25 or data[1]!=90):
            continue
        if kind=='charged' and (data[0]!='B' or data[2]!=-1):
            continue
        spec=(*spec[:4],680*spec[4]/560,*spec[5:])
        for values,sign in product(((560,150,82,39100),(620,100,82,39249)),(-1,1)):
            jobs.append(((caps,spec),values,sign))
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=1) as pool:
        rows=pool.map(trial,jobs,chunksize=1)
    (gain.MODULE/'results/filter-faults.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
