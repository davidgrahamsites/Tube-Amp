"""Bound the gain error at each 264 mA opening. Analyze stored samples only."""
from pathlib import Path
import json
import sys
import math
import numpy as np
import shunt_phase as phase
from shunt_phase import win,d,s,b,read,sha

OPEN=win.LIMITS['open_A']
N=phase.K
SCENARIOS=((132,400,256),(220,400,512),(242,400,256),(220,800,256),
           (132,4000,128),(220,4000,128),(242,4000,128))
KEYS=('open_A','before_second_A')


def reduce_trace(values,eligible,split):
    # After the half-cycle mask, each indicated current is u*(1+gain) + v.
    # Reduce the squared currents before and after the first opening independently.
    assert len(values)==len(eligible)
    u=abs(values[:N+split])/s.SHUNT*eligible[:N+split]
    v=win.DELTA*eligible[:N+split]
    a=np.exp(-np.arange(split-1,-1,-1,dtype=float)/b.RATE)*(-math.expm1(-1./b.RATE))
    decay=math.exp(-split/b.RATE)
    assert abs(a.sum()+decay-1)<1.e-13
    def coeff(t):
        assert min(t)>=0.
        return float(np.mean(t[N-b.N:N])),float(a@t[N:])
    blocks=[coeff(t)for t in [u*u,2*u*v,v*v]]
    return dict(first=[x[0]for x in blocks],next=[x[1]for x in blocks],memory=decay)


def pair(x,gain):
    def poly(k):
        a,b0,c=x[k]
        h=1.+gain
        return (a*h+b0)*h+c
    first=math.sqrt(poly('first'))+b.SPREAD
    second=math.sqrt(x['memory']*first*first+poly('next'))
    return first,second


def upper(traces,gain):
    return tuple(map(max,zip(*(pair(t,gain)for t in traces),strict=True)))


def boundary(traces,index):
    # Find equality only. A negative gain has no physical use as a positive error allowance.
    low,high=-.20,.20
    assert upper(traces,low)[index]<OPEN<upper(traces,high)[index]
    for _ in range(46):
        probe=(low+high)/2
        if upper(traces,probe)[index]<OPEN:low=probe
        else:high=probe
    assert upper(traces,low)[index]<OPEN<=upper(traces,high)[index]
    return [low,high]


def summarize(path,signals,period):
    old=read(path)
    assert not old['release']and not old['hardware_verified']and not old['operation_authorized']
    assert old['limits_A']==win.LIMITS and old['period_ms']==period
    split=period*b.RATE//1000
    base=[]
    for _,v,reference in signals:
        err,masks,_,_=list(phase.masks(reference))[-1]
        assert err==.01
        for mask in masks:base.append(reduce_trace(v,mask,split))
    assert len(base)==4
    fits={key:boundary(base,j)for j,key in enumerate(KEYS)}
    controls=[]
    rows={}
    for label in phase.LABELS:
        selected=old['results'][label]
        gain=selected['gain']
        extreme=selected['envelopes'][-1]
        maxima=extreme['maxima']
        assert selected['extra_A']==b.SPREAD and extreme['reference_error_V']==.01
        assert {k for k,x in maxima.items()if x>=win.LIMITS[k]}==set(extreme['over_reference'])
        for j,z in enumerate(upper(base,gain)):
            error=abs(z-maxima[KEYS[j]])
            controls.append(error)
            assert error<1.e-10
            assert (z<OPEN)==(gain<fits[KEYS[j]][0])
        rows[label]=dict(gain=gain,readings_A=maxima,
            opening_margin_A=min(OPEN-maxima[k]for k in KEYS),
            first_hit_A=OPEN-maxima[KEYS[0]],second_hit_A=OPEN-maxima[KEYS[1]],
            slow_margin_A=win.LIMITS['slow_first_A']-max(maxima['slow_first_A'],maxima['slow_second_A']),
            fast_margin_A=win.LIMITS['fast_peak_A']-maxima['fast_peak_A'],flags=extreme['over_reference'])
    # Directly replay each trial at its equality gain with the original time-domain reader.
    replay=[]
    for j,key in enumerate(KEYS):
        gain=sum(fits[key])/2
        actual=max(phase.readings(abs(v)*(1+gain)/s.SHUNT+win.DELTA,mask,
            old['line_Hz'],split,b.SPREAD)[key]for _,v,ref in signals for mask in list(phase.masks(ref))[-1][1])
        assert abs(actual-OPEN)<1.e-10
        replay.append(actual-OPEN)
    return dict(file=path.name,stamp=sha(path),line_V=old['line_V'],steps=old['steps'],period_ms=period,
                trace=old['cache_hash'],max_error_A=max(controls),options=rows,coefficients=base,
                at_no_gain_error_A=list(upper(base,0.)),gain_at_equality=fits,direct_delta_A=replay,
                archive_difference_A=old.get('archive_error_A'),archive_outside=old.get('archive_check',{}).get('missed'))


def run(root,line,msec,steps,verify):
    path=d.E/f'shunt-phase-{line}-{msec}-{steps}.json'
    signals,hz,_,_,_,_,stamp=phase.signals(root,line,msec,steps)
    result=summarize(path,signals,msec)
    assert result['trace']==stamp and result['line_V']==line and result['steps']==steps
    result.update(shift_error_V=.01,offset_A=win.DELTA,initial_spread_A=b.SPREAD,limits_A=win.LIMITS,
        inputs={p.name:sha(p)for p in [Path(__file__),*(Path(q.__file__)for q in (phase,win,phase.monitor,s))]},
        release=False,operation_authorized=False,hardware_verified=False,
        scope='Upper reading of each opening, with 10 mV reference error and arbitrary phase assignment within eight samples. Retain offset, count and opening allowance. A negative equality value means zero positive gain error already fails. Keep both hard trip comparisons.')
    out=d.E/f'opening-room-{line}-{msec}-{steps}.json'
    if verify:assert result==read(out)
    else:out.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('opening_room.py',line,msec,[round(v[0]*100,7)for v in result['gain_at_equality'].values()],
       [round(n*1000,5)for n in result['at_no_gain_error_A']],result['max_error_A'],flush=True)


if __name__=='__main__':
    for a in sys.argv[2:]:
        if a!='--check':
            args=tuple(map(int,a.split(':')))
            assert args in SCENARIOS
            run(Path(sys.argv[1]),*args,'--check'in sys.argv)
