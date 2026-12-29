"""Replay the continuous sensor from the saved warm-start SPICE traces at both spacings."""
from pathlib import Path
import sys
import json
import math
import numpy as np
from double_burst import SENSOR,read,sha,E,monitor,close
import separation

RATE=32000
N=RATE//10
LIMIT=.275
FAST=.450


def ceiling(squares,limit=LIMIT):
    """Largest opening RMS state at equality during this particular waveform."""
    assert len(squares)>0 and np.isfinite(squares).all() and min(squares)>=0
    base=monitor.state(squares,RATE,0.)
    a=np.exp(-np.arange(1,len(squares)+1)/RATE)
    start=float(min((limit**2-base)/a))
    if start<=0:return 0.
    assert abs(max(monitor.state(squares,RATE,start))-limit**2)<1e-11
    return math.sqrt(start)


def replay(v,rate,dt,hz,arms,stamp):
    assert rate==RATE
    q=(v*arms)**2
    first=3*N
    next_=first+dt*RATE//1000
    assert len(q)==next_+4*N
    z=float(np.mean(q[first-N:first]))
    s=q[first:]
    k=next_-first
    history=monitor.state(s,RATE,z)
    h=np.sqrt(history)
    block=monitor.state(s[k:],RATE,history[k-1])
    assert np.max(np.abs(history[k:]-block))<1e-11
    fastn=round(rate/hz)
    integ=np.r_[0.,np.cumsum(q)]
    f=np.sqrt(np.maximum(0.,(integ[fastn:]-integ[:-fastn])/fastn))[first-fastn+1:]
    sec=k+int(np.argmax(h[k:]))
    cross=np.flatnonzero(h>=LIMIT)
    trips=np.flatnonzero(f>=FAST)
    cap1=ceiling(s[:4*N])
    cap2=ceiling(s[k:])
    assert abs(h[sec]-LIMIT)<1e-11 or ((h[sec]<LIMIT)==(h[k-1]<cap2))
    return dict(open_A=z**.5,before_second_A=float(h[k-1]),end_A=float(h[-1]),
        fast_peak_A=float(max(f)),first_fast_s=float(stamp[first+trips[0]]) if trips.size else None,
        slow_first_A=float(max(h[:k])),slow_second_A=float(h[sec]),second_peak_s=float(stamp[first+sec]),
        first_slow_s=float(stamp[first+cross[0]]) if cross.size else None,
        replay_ceiling_A=[cap1,cap2])


def run(folder,line,ms,steps):
    name=f'gap-{line}-{ms}-{steps}' if ms!=400 else f'ht-{line}-{steps}'
    path=folder/(name+'.npz')
    meta=read(path.with_suffix('.json') if ms!=400 else E/f'continuity-{line}-{steps}.json')
    assert (meta['steps'],meta['line_V'])==(steps,line)
    assert meta['release'] is False and not meta['hardware_verified']
    if ms!=400:
        h=sha(Path(separation.__file__))
        old='58f39070332a7d3162d5fab0b3f90493837b5fd867c89106bbfbc8c77736e72f'
        assert meta['envelope_source']==h or (ms==800 and meta['envelope_source']==old)
    e=.7+ms*.001
    grid=np.arange(round(e/SENSOR.STEP)+1)*SENSOR.STEP
    with np.load(path) as data:
        t=data['t']
        assert len(t)==meta['samples'] and abs(t[-1]-e)<1e-9 and np.all(np.diff(t)>0.)
        samples=SENSOR.adc_samples(grid,np.interp(grid,t,data['i']),np.interp(grid,t,data['reference']))
    cal=read(monitor.CAL)
    assert cal['selected']['threshold_A']==LIMIT and SENSOR.RATE==RATE
    rows=[]
    for phase,(stamp,volts,ref) in enumerate(samples):
        assert abs(stamp[3*N]-.3-phase*.5/RATE)<1e-10
        for skew in (-SENSOR.PHASE_SKEW,0.,SENSOR.PHASE_SKEW):
            sign=np.interp(stamp-skew,stamp,ref)>=0
            for kind,bound in monitor.trials(volts,cal).items():
                for half,mask in enumerate((sign,~sign)):
                    q=replay(bound,RATE,ms,meta['hz'],mask,stamp)
                    if ms==400:
                        prev=meta['detector'][len(rows)]
                        assert prev['corner']==kind and prev['half']==half
                        close(prev['actual']['second']['peak_A'],q['slow_second_A'],1e-10)
                        assert prev['actual']['first_crossing_s']==q['first_slow_s']
                    rows.append(dict(phase=phase,skew_s=skew,corner=kind,half=half,**q))
    assert len(rows)==48
    summary={}
    for kind in monitor.CORNERS:
        members=[q for q in rows if q['corner']==kind]
        maxima={k:max(r[k] for r in members) for k in ('open_A','before_second_A','fast_peak_A','slow_first_A','slow_second_A','end_A')}
        ceiling_A=min(min(r['replay_ceiling_A']) for r in members)
        summary[kind]=dict(**maxima,strict_open_ceiling_A=ceiling_A,
            slow_crossings=sum(r['first_slow_s'] is not None for r in members),
            fast_crossings=sum(r['first_fast_s'] is not None for r in members),
            max_start_excess_A=maxima['before_second_A']-ceiling_A)
        print(line,ms,steps,kind,*[round(maxima[z]*1e3,4) for z in ('slow_second_A','fast_peak_A','before_second_A')],
              'bound',round(ceiling_A*1e3,4),summary[kind]['slow_crossings'],summary[kind]['fast_crossings'],flush=True)
    return dict(fixture=meta['fixture'],line_V=line,hz=meta['hz'],steps=steps,period_ms=ms,sha256=sha(path),
                summary=summary,cases=rows)


def analyze(folder,long=False):
    cases=[(220,400,256),(220,400,512),(220,800,256),(132,800,128),(242,800,128)]
    if long:cases+=[(line,4000,128) for line in (220,132,242)]
    runs=[run(folder,*q) for q in cases]
    record=dict(assumption='Offline one-second winding observer. No trip applied to SPICE. Do not use as a duty rating.',
                hardware_verified=False,release=False,slow_A=LIMIT,fast_A=FAST,hz=RATE,runs=runs,
                source={p.name:sha(p) for p in [Path(__file__),Path(separation.__file__),Path(monitor.__file__),monitor.CAL]})
    (E/('winding-spacings-full.json' if long else 'winding-spacings.json')).write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    analyze(Path(sys.argv[1]),'--extended' in sys.argv)
