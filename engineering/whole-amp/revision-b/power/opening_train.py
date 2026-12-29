"""Repeat one saved current record through the winding observer. This never restarts a circuit."""
from pathlib import Path
import json
import sys
import math
import numpy as np
import opening_room as room
from opening_room import OPEN,phase,b,d,s,read,sha,win
from shunt_phase import monitor
from repeat_sensor import cycle
from shunt_window import inhibit

CODE=sha(Path(__file__))
SLOW=win.LIMITS['slow_first_A']
FAST=win.LIMITS['fast_peak_A']
RATE=b.RATE


def run_mask(trace,mask,coefs,split,hz,gain):
    # Hold the whole first block, including the polarity eligibility of each sample.
    k=phase.K
    x=(abs(trace)*(1+gain)/s.SHUNT+win.DELTA)*mask
    first=float(np.sqrt(np.mean(x[k-b.N:k]**2))+b.SPREAD)
    q=x[k:k+split]**2
    period=split/RATE
    assert abs(period*hz-round(period*hz))<1.e-11
    memory=coefs['memory']
    assert memory==math.exp(-period)
    a,c,e=coefs['next']
    u=1.+gain
    step=(a*u+c)*u+e
    # Form the opening sequence. Include the initial spread once.
    target=step/(1.-memory)
    def opening(i):
        return math.sqrt(target+(first*first-target)*memory**(i-1))
    analytic=cycle(q,RATE,first*first,SLOW)
    assert abs(analytic['periodic_start_A']-math.sqrt(target))<1.e-10
    expected=room.pair(coefs,gain)
    assert max(abs(expected[i]-opening(i+1))for i in range(2))<1.e-10
    check=[]
    seeded=first**2
    for j in range(1,4):
        check.append(abs(seeded**.5-opening(j)))
        direct=monitor.state(q,RATE,seeded)
        if j==1:check.append(abs(max(direct)**.5-analytic['first_A']))
        seeded=float(direct[-1])
    check.append(abs(seeded**.5-opening(4)))
    assert max(check)<1.e-10
    # Include every wraparound window. The fast reader uses one rounded line cycle.
    n=round(RATE/hz)
    fast=s.rolling(np.r_[q[1-n:],q],n)
    assert len(fast)==split
    loc=int(np.argmax(fast))
    actual=math.sqrt(float(np.mean(q[(loc-n+1+np.arange(n))%split])))
    assert abs(actual-fast[loc]**.5)<1.e-10
    if first>=OPEN:hit=1
    elif target<=OPEN*OPEN:hit=None
    else:
        hit=1+int(math.ceil(math.log((target-OPEN*OPEN)/(target-first*first))/math.log(memory)))
        assert opening(hit-1)<OPEN<=opening(hit)
    return dict(openings_A=[opening(i)for i in (1,2,3,4)],first_opening_at_limit=hit,
              periodic_opening_A=math.sqrt(target),first_slow_A=analytic['first_A'],
              periodic_slow_A=analytic['periodic_A'],slow_trip=analytic['trip'],
              periodic_fast_A=actual,periodic_fast_peak_sample=loc,max_delta_A=max(check))


def overview(rows,record):
    def high(k):return max(v[k]for v in rows)
    starts=list(map(max,zip(*(v['openings_A']for v in rows),strict=True)))
    matched=record['readings_A']
    assert max(abs(a-b)for a,b in zip(starts[:2]+[high('first_slow_A')],
        [matched['open_A'],matched['before_second_A'],matched['slow_first_A']],strict=True))<1.e-10
    def block(i):return min((k for k in i if k is not None),default=None)
    opening=block(r['first_opening_at_limit']for r in rows)
    slow=block(r['slow_trip']['burst'] if r['slow_trip']else None for r in rows)
    peaks=dict(open_A=max(starts[0],high('periodic_opening_A')),
               slow_A=max(high('first_slow_A'),high('periodic_slow_A'),matched['slow_second_A']),
               fast_A=max(matched['fast_peak_A'],high('periodic_fast_A')))
    flags=[k for k,f in zip(peaks,(OPEN,SLOW,FAST),strict=True) if peaks[k]>=f]
    assert ('open_A'in flags)==(opening is not None) and ('slow_A'not in flags or slow or 'slow_second_A'in record['flags'])
    assert not record['flags']or flags
    return dict(gain=record['gain'],openings_A=starts,first_opening_at_limit=opening,
          periodic_opening_A=high('periodic_opening_A'),periodic_slow_A=high('periodic_slow_A'),
          periodic_fast_A=high('periodic_fast_A'),first_repeated_slow_trip=slow,
          max_delta_A=high('max_delta_A'),worst_A=peaks,flags=flags,observed_pair_flags=record['flags'])


def run(root,line,period,steps,verify):
    path=d.E/f'opening-room-{line}-{period}-{steps}.json'
    rec=read(path)
    assert rec['inputs']['opening_room.py']==sha(Path(room.__file__))
    assert sha(d.E/rec['file'])==rec['stamp']
    assert rec['limits_A']==win.LIMITS and not rec['operation_authorized']
    signals,hz,_,_,_,_,stamp=phase.signals(root,line,period,steps)
    assert rec['trace']==stamp and (rec['line_V'],rec['period_ms'],rec['steps'])==(line,period,steps)
    split=period*RATE//1000
    assert split>=inhibit.MIN_RECOVERY+inhibit.MAX_WIDTH and RATE==32000
    assert (OPEN,SLOW,FAST)==(.264,.275,.45)
    series=[]
    for _,v,ref in signals:
        uncertainty,masks,*_=list(phase.masks(ref))[-1]
        assert uncertainty==rec['shift_error_V']==.01
        for mask in masks:series.append((v,mask))
    block={}
    for key in phase.LABELS:
        info=rec['options'][key]
        trials=[run_mask(t,m,c,split,hz,info['gain']) for (t,m),c in zip(series,rec['coefficients'],strict=True)]
        block[key]=dict(overview(trials,info),trials=trials)
    data=dict(script=CODE,inputs={q.name:sha(q)for q in [path,*(Path(u.__file__)for u in
        (room,phase,monitor,win,inhibit,s))]},line_V=line,period_ms=period,steps=steps,
        frequency_Hz=hz,samples=split,trace=stamp,options=block,limits=win.LIMITS,
        operation_authorized=False,hardware_verified=False,release=False,
        scope='Repeat the indicated current block from the first event to just before the second. Hold each polarity mask and converter phase. Preserve the slow filter state and check the fast window across the seam. Keep the actual second event checks. No electrical restart, core temperature estimate or release.')
    output=d.E/f'opening-train-{line}-{period}-{steps}.json'
    assert CODE==sha(Path(__file__))
    if verify:assert data==read(output)
    else:output.write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
    print('opening_train.py',line,period,[(v['first_opening_at_limit'],v['first_repeated_slow_trip'],
       round(1000*v['periodic_opening_A'],4),round(1000*v['periodic_slow_A'],4))for v in block.values()],flush=True)


if __name__=='__main__':
    assert monitor.cycle is cycle
    for arg in sys.argv[2:]:
        if arg!='--check':
            args=tuple(map(int,arg.split(':')))
            assert args in room.SCENARIOS
            run(Path(sys.argv[1]),*args,'--check'in sys.argv)
