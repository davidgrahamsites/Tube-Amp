"""Replay the full active shutdown and bypass model using a specified timing."""
from contextlib import contextmanager
from unittest.mock import patch
import json,sys
import timing as setup
from timing import gate,measure
import entry_trial as e

ALL={k:list(e.test.models()) for k in setup.OPTIONS}


def path(k,i):
    return setup.E/f'active_{k}-{i:03d}.json'


def adjust(text,option):
    # The active deck uses these two original commands exactly once.
    for name,before,permit in zip(('Vstage0','Vallow'),('1.506','3.006'),setup.OPTIONS[option]):
        key,=[s for s in text.splitlines() if s.startswith(name+' ')]
        assert key.endswith(f'PWL(0 0 {before} 0 {before}1 1)')
        new=key.split('PWL')[0]+f'PWL(0 0 {round(permit+.006,6)} 0 {round(permit+.0061,6)} 1)'
        text=text.replace(key+'\n',new+'\n')
    return text

@contextmanager
def revise(option,line):
    original=e.entry
    observe=e.simulate.observe
    duty=e.readings
    permitted=[setup.EDGE,*setup.OPTIONS[option]]
    times=[round(x+.006,6)for x in permitted]
    def series(net,*args,**kwargs):
        return adjust(original(net,*args,**kwargs),option)
    def stress(t,lead,drop,stage,coil,hz,res,after):
        assert after[0]==times[0]
        return duty(t,lead,drop,stage,coil,hz,res,times)
    def capture(get,mode):
        old=observe(get,mode)
        t=get('time')
        d=get('v(charge)')-get('v(main)')
        marks=[measure(t,get('v(htct)'),get('v(heater)'),d,60 if line<150 else 50,s)
               for s in [setup.EDGE,setup.EDGE+.06,1.8,*permitted[1:]]]
        return dict(old,permission=marks)
    bank=e.simulate.boot.cold.startup501.mains.startup.m.bank
    detector=bank.sample
    archive={}
    def sample(times,*args):
        assert tuple(times)==(1.5,3.)
        # Keep the former sample times as a negative control on identical data.
        for label,when in [('original',times),('specified',setup.OPTIONS[option])]:
            pair=detector(when,*args)
            archive[label]=dict(times=list(when),marks=pair,
                ratios=[bank.decide(m,i,1.) for i,m in enumerate(pair)])
        return archive['specified']['marks']
    with patch.object(bank,'sample',sample),patch.object(e,'entry',series),patch.object(e,'readings',stress), \
         patch.object(e.simulate,'observe',capture), \
         patch.object(e.simulate,'SAVE',e.simulate.SAVE+' v(htct) v(heater)'):
        yield archive


def check_hash(k,i,row):
    spec=ALL[k][i][1]
    with revise(k,spec[0]):
        value=e.verify(row,spec,closure=1.106)
    marks=row['observed']['permission']
    assert [round(m['time_s'],6)for m in marks]==[1.10,1.16,1.8,*setup.OPTIONS[k]]
    for key,t in [('original',(1.5,3.)),('specified',setup.OPTIONS[k])]:
        report=row['sampler'][key]
        assert tuple(report['times'])==t
        assert len(report['marks'])==len(report['ratios'])==2
    return value


def vote(row):
    a,b,_,c,d=row['observed']['permission']
    return [gate.check(x,stage)for x,stage in zip([a,b,c,d],['delayed','confirm','first','final'])]


if __name__=='__main__':
    assert __debug__
    _,k,idx,attempt,*save=sys.argv
    i=int(idx)
    spec=ALL[k][i][1]
    with revise(k,spec[0]) as results:
        row=e.record(spec,method=11+int(attempt),closure=1.106)
    row['sampler']=results
    print('legacy and requested',results,'actual',[x['always']for x in vote(row)],
          row['result']['charge_screen'],row['result']['limits_met'],flush=True)
    val=check_hash(k,i,row)
    text=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if save==['--save']:
        path(k,i).write_text(text)
    assert text==path(k,i).read_text()
    print(k,i,attempt,val,[x['always']for x in vote(row)])
