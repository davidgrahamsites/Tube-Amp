"""Compare fixed and load-dependent decision times. Do not allow retries after a rejected bypass command."""
from pathlib import Path
from itertools import product
import json,sys
from unittest.mock import patch
from hashlib import sha256
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
sys.path.insert(0,str(HERE.parent))
import restart_study as run
from front_study import measure
import early_gate as gate

# First moving contact, then a classification cycle and one of two command pairs.
EDGE=1.1
FAST=1.8
SLOW=3.4
def profiles():
    for line,deg,c in product((132,242,108,198),(0,90),(-1,1)):
        for kind in ('cold','muted_idle','playing_load','empty_hot'):
            yield (line,deg,c,kind,1.02 if line in (132,242) else .98)

def modify(net,raw,start):
    v,deg,c,kind,scale=raw
    if kind!='empty_hot':
        return net,start
    # Bound a fully discharged supply with warm copper and a persistent idle drain.
    for key,pwl in [('Vlive','PWL(0 0 .0001 1)'),('Vlead',None),('Vstage0',None),('Vallow',None)]:
        old,=[s for s in net.splitlines() if s.startswith(key+' ')]
        if pwl is None:
            tail=old.split('PWL(')[1].rstrip(')').split()
            t=round(float(tail[-4])-start,7)
            pwl=f'PWL(0 0 {t} 0 {round(t+.0001,7)} 1)'
        net=net.replace(old+'\n',' '.join(old.split()[:3])+' '+pwl+'\n')
    return net,0.

OPTIONS={'fixed':(3.,3.4),'early':(FAST,3.),'late':(SLOW,4.6)}

def settings(raw,window):
    v,deg,c,kind,scale=raw
    mode='muted_idle' if kind=='empty_hot' else kind
    first,last=OPTIONS[window]
    return (v,deg,c,mode),dict(scale=scale,first=first,last=last,closure=1.106)


def model():
    return run.clamp.read_model(run.DEFAULT)


def expected(raw,option):
    case,settings_=settings(raw,option)
    net,at=run.build(case,model(),**settings_)
    return modify(net,raw,at)[0]


def solve(raw,option,step):
    case,settings_=settings(raw,option)
    make=run.build
    def prepare(*a,**kw):
        net,at=make(*a,**kw)
        return modify(net,raw,at)
    extra={}
    def observe(t,ct,h,d,hz,when):
        if when==.08:
            extra['read']=measure(t,ct,h,d,hz,FAST)
        return measure(t,ct,h,d,hz,when)
    with patch.object(run,'build',prepare),patch.object(run,'measure',observe):
        row=run.run(case,model(),step=step,**settings_)
    return dict(row,trial=list(raw),decision=extra['read'],option=option)


def verify(row,raw,option):
    assert tuple(row['trial'])==raw and row['option']==option
    assert sha256(expected(raw,option).encode()).hexdigest()==row['sha256']
    assert [m['time_s'] for m in row['marks']]==[.08,1.1,1.16,*OPTIONS[option]]
    assert row['decision']['time_s']==FAST
    return [gate.check(m,s)for s,m in zip(('delayed','confirm','first','final'),row['marks'][1:])]

def path(option,i):
    return E/f'{option}-{i:03d}.json'

ALL={k:list(profiles())for k in OPTIONS}

def check_hash(option,i,row):
    return verify(row,ALL[option][i],option)

if __name__=='__main__':
    assert __debug__
    _,option,idx,n,*save=sys.argv
    i=int(idx)
    step=[40e-6,20e-6,10e-6][int(n)]
    row=solve(ALL[option][i],option,step)
    votes=check_hash(option,i,row)
    text=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if save==['--save']:
        path(option,i).write_text(text)
    assert path(option,i).read_text()==text
    print(option,i,n,[v['always'] for v in votes],flush=True)

