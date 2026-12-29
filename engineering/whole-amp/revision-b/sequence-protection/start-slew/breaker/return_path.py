"""Check residual feed current with a local return at the primary switch output."""
from unittest.mock import patch
from paired import a,params,split,measure
import json,sys

def adapt(d,mode):
    if mode=='none':return d
    # Each leg stands for four series 1.82 Mohm, plus or minus one percent.
    ra=1.82e6*(.99 if mode=='short' else 1.01)
    net=f'RreturnA aftercut 0 {4*ra}\n'
    if mode!='open':net+=f'RreturnB aftercut 0 {(3 if mode=="short" else 4)*ra}\n'
    return a.swap(d,'.end',net+'.end')

def model(p):
    d=adapt(split(p),p['return_path'])
    if p.get('primary_blind'):
        d=a.swap(d,'Sbad lat 0 bad 0 CLEAR','* Primary power detector stuck high')
    if p.get('zero_leak'):d=d.replace('I=.0001*tanh','I=0*tanh')
    return d

def jobs():
    for law in ('fet',1,3):
        for mode in ('both','open','short'):
            for delay in (10,90):
                yield 'hot',params(return_path=mode,law=law,event='guard',initial=267,
                     monitor=delay,oc=False,fail='A',aux_weld=True)
            yield 'reverse',params(return_path=mode,law=law,event='guard',initial=285.424,
                      monitor=90,oc=False,fail='A',aux_weld=True,zero_leak=True)
        for initial in [0.,267.]:
            yield 'current',params(return_path='open',law=law,initial=initial,main_oc=True,aux_weld=True)
        for failed in ['primary','backup','both']:
            yield 'supply',params(return_path='open',law=law,event='guard',initial=267,
                monitor=90,oc=False,primary_blind=failed!='backup',supply=failed=='primary',fail='A')
    for delay in (10,90):
        yield 'check',params(return_path='open',law=1,event='guard',initial=267,monitor=delay,
                             oc=False,fail='A',aux_weld=True,ns=25)
        yield 'common_current',params(return_path='open',event='guard',initial=267,monitor=delay,
                         main_oc=True,primary_blind=True,supply=False,fail='A')
    yield 'empty',params(return_path='open',event='guard',initial=0.,monitor=90,oc=False,fail='A',aux_weld=True)
    yield 'stall',params(return_path='open',event='guard',initial=267,monitor=90,oc=False,fail='both',stuck='both')
if __name__=='__main__':
    rows=[]
    with patch.object(a,'primary',model):
        for i,(kind,p) in enumerate(jobs()):
            d=measure(p)
            rows.append(dict(index=i,group=kind,**d))
            print(i,kind,round((d['port_us'] or 0)-100,5),round(d['port_tail_A']*1e6,4),flush=True)
    dest=a.E/'return.json'
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert __debug__ and rows==json.loads(dest.read_text())
