"""Replay a quiet bias fault near the lower limit of the *physical* charge.
Do not substitute this local exercise for the complete startup sequence.
"""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import sys
import re
import json
import numpy as np
import opening as op
from opening import bias
import bias_reserve_measurement as threshold

TARGET=35.+.004
EXTRA=('p440','proof_shunt','bias_filter','b_early','b_pre','href')
FAULT=bias.FAULT
NOMINAL=bias.simulate


def check(deck,t,w):
    ic=next(l for l in deck.splitlines() if l.startswith('.ic '))
    expected={k:float(v) for k,v in re.findall(r'v\(([^)]+)\)=([^ ]+)',ic)}
    actual={k:float(w[k][0]) for k in expected}
    error=max(abs(actual[k]-v) for k,v in expected.items())
    assert t[0]<1e-6 and error<.01,(expected,actual)
    prior=np.linspace(FAULT-.050,FAULT,201)
    def mag(n):
        return -np.interp(prior,t,w[n])
    result=dict(first_time_s=float(t[0]),ic_error_V=error,
                first_ic_V=actual,source_block_V=float(min(mag('bias_grid')-mag('p440'))),
                pre_max_V=float(max(mag('p440'))),idle_max_A=float(max(abs(mag('proof_shunt')))/threshold.RSH))
    for n in ('bias_out','bias_grid','hold_cap'):
        v=mag(n)
        result[n]=dict(min_V=float(min(v)),max_V=float(max(v)),end_V=float(v[-1]))
    valid=all(result[n]['min_V']>=35.+(0. if n=='hold_cap' else threshold.VERR) and
               result[n]['max_V']<=48.-threshold.VERR for n in ('bias_out','bias_grid','hold_cap'))
    result.update(possible_with_cap_error=bool(valid and result['source_block_V']>=5.1 and
           result['pre_max_V']<=29.95 and result['idle_max_A']<50e-6))
    return result


def run(folder,index,step=35e-6):
    job=list(bias.cases())[index]
    job.update(step=step)
    line=job['line']
    assert job['uF']==8==threshold.MIN_C and threshold.VERR==.05
    d=op.idle_only(bias.protected((folder/f'basis-{line}.cir').read_text(),job['uF']))
    assert 'Rbranch bias_grid hold_cap 100k' in d
    nodes=tuple(re.findall(r'v\(([^)]+)\)=',next(l for l in d.splitlines() if l.startswith('.ic '))))
    key=dict(index=index,case=job,target_V=TARGET,source=bias.fixture_hash(d),
             code={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(bias.__file__),
               Path(op.__file__),Path(op.transition.__file__),Path(threshold.__file__),Path(bias.hold.__file__),Path(__file__).with_name('latency.py'))})
    file=folder/('bias-floor-'+sha256(json.dumps(key).encode()).hexdigest()[:16]+'.json')
    if file.exists() and (old:=json.loads(file.read_text()))['key']==key:return old
    print('start',index,job,flush=True)
    captures=[]
    def trace(deck,end,step):
        # Request all seed nodes on both traces. Leave the electrical network alone.
        with patch.object(bias,'SENSE',tuple(dict.fromkeys(bias.SENSE+EXTRA+nodes))):
            try:t,w,used=NOMINAL(deck,end,step)
            finally:bias.hold.SP.cmd('remcirc')
        captures.append(dict(deck=bias.fixture_hash(deck),check=check(deck,t,w),step_s=used))
        return t,w,used
    # Start with an estimated value. Refine using the actual start and playback loads.
    initial=32.2 if line in (235.4,242,132) else 33.
    result=dict(key=key,attempts=captures)
    with patch.object(bias,'fault_deck',lambda d,f,c:op.primary(d,f,c,1.,10.)),patch.object(bias,'simulate',trace):
        for attempt in range(5):
            deck,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={-initial:.10f}',d)
            assert n==1
            if job['fault']=='R40 open':
                from latency import detect
                trip=detect(deck,job['fault'],step,1.85)
            else:
                trip=bias.detect(deck,job['fault'],step)
            z=captures[-1]['check']
            error=TARGET-z['hold_cap']['min_V']
            print('adjust',index,initial,error,z['possible_with_cap_error'],flush=True)
            if abs(error)<.003:break
            initial+=error*np.exp((FAULT-.05)/(100000.*8.e-6))
        else:raise ValueError(captures)
        assert z['possible_with_cap_error'],z
        when=max(trip['commands_s'].values())
        res=bias.stress(job,deck,when)
        a=captures[-1]['check']
        assert a['possible_with_cap_error'] and abs(a['hold_cap']['min_V']-TARGET)<.004,a
        result.update(trip=trip,observed=res,advancing_seed_V=-initial)
    print('done',index,a['hold_cap'],when,max(x['plate_W']['mean100_max_after'] for x in res['tubes'].values()),flush=True)
    file.write_text(json.dumps(result,allow_nan=False))
    return result


def suite(folder):
    cases=[(i,35.e-6) for i in (3,4,0,2,1,5,6,11,12,9,10,7,8)]+[(3,17.5e-6),(12,17.5e-6)]
    results=[]
    for i,step in cases:
        try:
            results.append(run(folder,i,step))
        except (RuntimeError,AssertionError,ValueError) as exc:
            print('rejected',i,step,str(exc)[:290],flush=True)
            results.append(dict(index=i,step=step,rejected=str(exc)[:490]))
    output=dict(hardware_verified=False,release=False,scope='Last 50 ms on the quiet fixture only. A +50 mV indication error in the reserve magnitude may permit a true 35 V. Check scheduled samples, the actual trip and a separate primary opening replay. Use 8 uF as a lower stress limit. Neither the proof estimator nor a real capacitor is guaranteed to accept exactly 8 uF.',
                rows=results)
    (bias.m.OUT/'bias-floor.json').write_text(json.dumps(output,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':suite(Path(sys.argv[1]))
