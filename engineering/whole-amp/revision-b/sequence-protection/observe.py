"""Retain every sample and both winding halves. No latch reset or hardware action."""
from math import sqrt,exp
from pathlib import Path
import numpy as np
from warm import ph,BASE
from opening_room import SCENARIOS
import opening_train as previous

RATE=ph.b.RATE
N=ph.b.N
K=ph.K
OPEN,SLOW,FAST=previous.OPEN,previous.SLOW,previous.FAST
assert (RATE,N,K,OPEN,SLOW,FAST)==(32000,3200,9600,.264,.275,.45)
assert (ph.b.SPREAD,ph.s.SHUNT,ph.s.STEP,ph.SKEW)==(.0005,.1,.00001,8)
assert ph.win.inhibit.MIN_RECOVERY==9600 and ph.win.inhibit.MAX_WIDTH==N
ARCHIVE=BASE/'evidence'
LIMITS=dict(open_A=OPEN,slow_A=SLOW,fast_A=FAST)

def records():
    rows={}
    for line,ms,steps in SCENARIOS:
        path=ARCHIVE/f'opening-train-{line}-{ms}-{steps}.json'
        prior=ph.read(path)
        assert prior['script']==ph.sha(Path(previous.__file__))
        assert not any(prior[k]for k in ('release','hardware_verified','operation_authorized'))
        assert prior['limits']==ph.win.LIMITS
        rows[line,ms]=prior
    assert len(rows)==7 and sum(bool(d['flags'])for q in rows.values() for d in q['options'].values())==17
    return rows

def flags(row):
    return [k for k,val in LIMITS.items() if row[k]>=val]

def check(q,split,hz):
    extra=len(q)-K-3*split
    assert extra in (0,32) and split>=N+9600 and (split*hz)%RATE==0
    assert np.isfinite(q).all() and q.min()>=0
    win=round(RATE/hz)
    memory=exp(-split/RATE)
    first=float(sqrt(float(np.mean(q[K-N:K])))+ph.b.SPREAD)
    slow=ph.monitor.state(q[K:],RATE,first**2)
    fast=ph.s.rolling(q,win)[K-win+1:]
    assert len(fast)==len(slow)==3*split+extra and min(np.min(slow),np.min(fast))>=-1.e-13
    opens=[first]+np.sqrt(slow[split-1::split]).tolist()
    blocks=q[K:K+3*split].reshape(3,split)
    # The three zero-seed endpoints give separate forcing values for the one-second filter.
    zero=[ph.monitor.state(x,RATE,0.)for x in blocks]
    force=[float(x[-1])for x in zero]
    fixed=[sqrt(f/(1-memory))for f in force]
    decay=np.exp(-np.arange(1,split+1)/RATE)
    opening_error=state_error=0.
    for start,stop,trace,offset in zip(opens[:-1],opens[1:],slow[:3*split].reshape(3,split),zero,strict=True):
        opening_error=max(opening_error,float(abs(stop-sqrt(memory*start**2+offset[-1]))))
        state_error=max(state_error,float(np.max(np.abs(trace-(offset+decay*start**2)))))
    def crossing(x,limit):
        where=np.flatnonzero(x>=limit**2)
        return int(where[0]) if len(where)>0 else None
    # Comparison only. The guard never treats these three samples of the circuit state
    # space as a bound on any unsolved future circuit state.
    upper=max(first,*fixed)
    assert max(opens)<=upper+1.e-10
    peak=max(sqrt(float(np.max(z+decay*upper**2)))for z in zero)
    # Include all 9 wraparounds, preserving the half and the converter phase.
    seams=[sqrt(float(np.max(ph.s.rolling(np.r_[a[1-win:],b[:win-1]],win))))for a in blocks for b in blocks]
    observed=dict(open_A=max(opens),slow_A=sqrt(float(slow.max())),fast_A=sqrt(float(fast.max())))
    bound=dict(open_A=upper,slow_A=max(peak,observed['slow_A']),fast_A=max(observed['fast_A'],*seams))
    assert max(opening_error,state_error)<1.e-10 and all(bound[k]>=v-1.e-10 for k,v in observed.items())
    return dict(openings_A=opens,slow_A=np.sqrt(slow[:3*split].reshape(3,split).max(axis=1)).tolist(),
           fast_A=np.sqrt(fast[:3*split].reshape(3,split).max(axis=1)).tolist(),forcing_A2=force,fixed_A=fixed,
           extra_samples=extra,extra_slow_A=sqrt(float(slow[-extra:].max())) if extra else None,
           extra_fast_A=sqrt(float(fast[-extra:].max())) if extra else None,
           observed=observed,replay=bound,opening_error_A=opening_error,state_error_A2=state_error,
           first_slow_sample=crossing(slow,SLOW),first_fast_sample=crossing(fast,FAST),
           seam_fast_A=max(seams))

def combined(rows):
    def peak(k):
        return {name:max(d[k][name]for d in rows)for name in LIMITS}
    def maxima(k):
        return list(map(max,zip(*(d[k]for d in rows),strict=True)))
    direct,replay=peak('observed'),peak('replay')
    opens=maxima('openings_A')
    return dict(openings_A=opens,first_limit=next((i+1 for i,v in enumerate(opens) if v>=OPEN),None),
        slow_A=maxima('slow_A'),fast_A=maxima('fast_A'),forcing_A2=maxima('forcing_A2'),fixed_A=maxima('fixed_A'),
        direct=direct,direct_flags=flags(direct),replay=replay,replay_flags=flags(replay),
        opening_error_A=max(d['opening_error_A']for d in rows),
        state_error_A2=max(d['state_error_A2']for d in rows),histories=rows)

def data(grid,stim,ref,ms,hz,archive,extra=0):
    split=ms*RATE//1000
    assert hz==archive['frequency_Hz']
    assert len(grid)==len(stim)==len(ref) and np.all(np.diff(grid)>0)
    assert np.all(np.isfinite(stim)) and np.all(np.isfinite(ref))
    samples=list(ph.s.adc_samples(grid,stim,ref))
    assert len(samples)==2
    channels=[]
    for i,(t,v,r) in enumerate(samples):
        assert len(t)==K+3*split+extra and abs(t[K]-.3-i*.5/RATE)<1.e-11
        err,masks,*_=list(ph.masks(r))[-1]
        assert err==.01 and len(masks)==2 and min(r)<-.1<.1<max(r)
        for j,mask in enumerate(masks):
            # Preserve the original conservative assignment even when a longer
            # record would resolve some of the last eight samples in block 3.
            mask[K+3*split-ph.SKEW:K+3*split]=True
            channels.append((i,j,v,mask))
    result={}
    for key in ph.LABELS:
        gain=archive['options'][key]['gain']
        tests=[]
        for phase,half,volts,mask in channels:
            x=(abs(volts)*(1+gain)/ph.s.SHUNT+ph.win.DELTA)*mask
            tests.append(dict(phase=phase,half=half,**check(x*x,split,hz)))
        result[key]=dict(gain=gain,**combined(tests))
    return result
