"""Bound command-to-port delay on empty and charged starts with local return."""
import json,sys
from unittest.mock import patch
from return_path import a,model,params,measure

def jobs():
    for delay in (10,60,80,90):
        for law in ('fet',1,3):
            for start in (0.,267.):
                for fail in ('A','B'):
                    yield 'welded',params(return_path='open',law=law,event='guard',initial=start,fail=fail,
                             monitor=delay,oc=False,aux_weld=True,ns=25 if law==1 else 100)
                yield 'blind',params(return_path='open',law=law,event='guard',initial=start,fail='A',
                             monitor=delay,oc=False,supply=False)
    for delay in (10,60,80):
        for start in (0.,267.):
            yield 'active',params(return_path='open',initial=start,event='guard',monitor=delay,
                        fail='A',aux_weld=True,main_oc=True,force=True,phase=1.2)
            yield 'slow',params(return_path='open',initial=start,event='guard',monitor=delay,fail='both',
                         oc=False,prop=20.,pull_open=True)
if __name__=='__main__':
    rows=[]
    with patch.object(a,'primary',model):
        for i,(kind,p) in enumerate(jobs()):
            d=measure(p)
            rows.append(dict(index=i,group=kind,**d))
            print(i,kind,round((d['port_us'] or 0)-100,5),round(d['port_tail_A']*1e6,4),flush=True)
    dest=a.E/'qualify.json'
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert __debug__ and rows==json.loads(dest.read_text())
