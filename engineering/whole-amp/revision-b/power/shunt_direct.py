"""Verify the projection against each sample of the 400 ms pair. Retain the slow state."""
from pathlib import Path
import json
import sys
import numpy as np
import shunt_window as w
from shunt_window import b,d,s,read,sha,monitor,choice,LIMITS


def direct(samples,cal,hz,gain,bump):
    tables=cal.values(gain,w.OFFSET,bump)
    split=4*b.N
    rate=b.RATE
    length=round(rate/hz)
    rows=[]
    worst=0.
    for index,(phase,skew,half) in enumerate(cal.tags):
        t,v,ref=samples[phase]
        assert len(t)==11*b.N
        mask=(np.interp(t-skew,t,ref)>=0)^bool(half)
        a=abs(v)*(1+gain)/s.SHUNT+w.DELTA
        sq=np.square(mask*a)
        start=(float(np.mean(sq[2*b.N:3*b.N]))**.5+bump)
        state=monitor.state(sq[3*b.N:],rate,start*start)
        worst=max(worst,float(np.max(abs(state-tables[index]))))
        out=state**.5
        f=np.sqrt(np.maximum(0,s.rolling(sq,length)[3*b.N-length+1:]))
        assert f.shape==out.shape==(2*split,)
        rows.append(dict(phase=phase,skew_s=skew,half=half,open_A=start,
                 before_second_A=float(out[split-1]),slow_first_A=float(max(out[:split])),
                 slow_second_A=float(max(out[split:])),fast_peak_A=float(max(f))))
    assert worst<1.e-11
    return w.maxima(rows),worst


def trial(root,line,n):
    source=read(w.RESULT)
    cfg=choice.trial.check(line,n)
    stored=read(cfg)
    meta,x,_,receipt=choice.energy.signals(root,line,n)
    assert stored['capture']==receipt and all(stored[k]==v for k,v in meta.items())
    grid=np.arange(round(d.END/s.STEP)+1)*s.STEP
    samples=list(s.adc_samples(grid,np.interp(grid,x['time'],x['htct']),np.interp(grid,x['time'],x['heater'])/12))
    cal,worst=b.build(samples)
    high,err=direct(samples,cal,meta['line_hz'],w.GAIN,0.)
    assert abs(high['slow_second_A']-stored['detector']['stats']['high_slow']['second_A'])<1.e-11
    assert abs(high['fast_peak_A']-max(stored['detector']['stats']['high_fast'][k]for k in ('first_A','second_A')))<1.e-11
    match=[q for q in source['runs']if (q['line_V'],q['period_ms'],q['steps'])==(line,400,n)]
    earlier=max(abs(high[k]-match[0]['reference'][k])for k in LIMITS) if match else None
    # Independent ngspice acquisitions can have different accepted time points.
    if match:assert earlier<1.e-7,(earlier,high,match[0]['reference'])
    worst=max(err,worst)
    pairs={}
    for row in source['options']:
        label=row['label']
        bound=w.intervals(high,400,row['gain'])
        exact,err=direct(samples,cal,meta['line_hz'],row['gain'],b.SPREAD)
        worst=max(err,worst)
        assert all(bound[k]['lower_A']-1.e-11<=v<=bound[k]['upper_A']+1.e-11 for k,v in exact.items())
        held=[k for k,v in LIMITS.items()if exact[k]>=v]
        if match:
            archived=match[0]['comparison'][label]
            assert w.classify(bound)['hold']==archived['hold']
            assert w.classify(bound)['lower_reaches']==archived['lower_reaches']
        assert set(held).issubset(w.classify(bound)['hold'])
        assert set(w.classify(bound)['lower_reaches']).issubset(held)
        pairs[label]=dict(maxima=exact,hold=held,bounds=bound,cycle=choice.propagate(cal,row['gain'],b.SPREAD))
    deps=[Path(m.__file__)for m in (w,choice,b,monitor,choice.energy)]+[Path(__file__),w.RESULT,cfg]
    result=dict(inputs={p.name:sha(p) for p in deps},line_V=line,steps=n,source_hash=receipt['cache_sha256'],
                high=high,archive_difference_A=earlier,max_residual_A2=worst,comparison=pairs,
                method='Apply a 0.5 mA extra first opening state to the high-indication case. Replay all 12 timing and half-cycle assignments in the forward model. Copy only the second block of detector samples for third and periodic figures. No third circuit event simulated.',
                hardware_verified=False,release=False,operation_authorized=False)
    out=d.E/f'shunt-direct-{line}-{n}.json'
    if '--check'in sys.argv:assert read(out)==result
    else:out.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('shunt_direct.py',line,n,worst,earlier,pairs['RESI_solder']['maxima'],flush=True)


if __name__=='__main__':
    for key in sys.argv[2:]:
        if not key.startswith('--'):trial(Path(sys.argv[1]),*map(int,key.split(':')))
