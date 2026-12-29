"""Stress half-cycle assignment on the modeled reference. Never apply this to a live instrument."""
from pathlib import Path
import json
import sys
import numpy as np
import shunt_window as win
import winding as offline
from shunt_window import s,b,d,read,sha,monitor,choice,onset

assert Path(offline.__file__).resolve()==d.E.parent/'commission/winding.py'
SKEW=offline.SKEW
assert SKEW==8 and SKEW/s.RATE==s.PHASE_SKEW and b.RATE==offline.RATE==32000
assert (offline.SLOW,offline.FAST)==(.275,.45)
ERRORS=(0.,.001,.01)
LABELS=('CB349','RESI_trim','RESI_raw','RESI_solder')
K=3*b.N
KEYS=tuple(win.LIMITS)


def signals(folder,line,period,steps):
    if period==400:
        meta,x,_,receipt=choice.energy.signals(folder,line,steps)
        record=d.E/f'winding-energy-{line}-{steps}.json'
        assert read(record)['capture']==receipt
        direct=d.E/f'shunt-direct-{line}-{steps}.json'
        control=read(direct)
        assert control['line_V']==line and control['steps']==steps
        t=x['time']
        stim=x['htct']
        ref=x['heater']/12
        hz=meta['line_hz']
        prior=control['high']
        deps=[direct,record]
        stamp=receipt['cache_sha256']
        path=choice.energy.capture.path(folder,line,steps)
        assert sha(path)==stamp
    else:
        path=folder/f'gap-{line}-{period}-{steps}.npz'
        meta=read(path.with_suffix('.json'))
        assert meta['envelope_source']==sha(Path(onset.separation.__file__))
        assert not meta['hardware_verified'] and not meta['release']
        with np.load(path,allow_pickle=False) as z:
            t,stim,ref=z['t'],z['i'],z['reference']
        mark,=[q for q in read(win.RESULT)['runs']if(q['line_V'],q['period_ms'],q['steps'])==(line,period,steps)]
        assert mark['fixture']==meta['fixture'] and len(t)==meta['samples']
        hz=meta['hz']
        prior=mark['reference']
        control=None
        deps=[win.SPACING]
        stamp=sha(path)
    end=.7+.001*period
    assert len(t)==len(stim)==len(ref) and abs(t[-1]-end)<1.e-8 and np.all(np.diff(t)>0.)
    grid=np.arange(round(end/s.STEP)+1)*s.STEP
    acquired=list(s.adc_samples(grid,np.interp(grid,t,stim),np.interp(grid,t,ref)))
    assert len(acquired)==2 and hz in (50,60)
    assert all(len(q[0])==K+period*b.RATE//1000+4*b.N for q in acquired)
    return acquired,hz,control,prior,deps,path.name,stamp


def masks(reference):
    # Match the original constant-edge interpolation at all 17 integer delays.
    # For the envelope let the unrecorded outside samples take either sign.
    window=np.lib.stride_tricks.sliding_window_view(np.pad(reference,SKEW,mode='edge'),2*SKEW+1)
    low=window.min(axis=1)
    high=window.max(axis=1)
    for err in ERRORS:
        minimum,maximum=low-err,high+err
        both=(minimum<0)&(maximum>=0)
        a=(maximum>=0,minimum<0)
        if err>0:
            actual=offline.assign(reference,err)
            for i,e in enumerate(a):assert np.array_equal(actual[i][1],e[SKEW:-SKEW])
        for y in a:y[:SKEW]=y[-SKEW:]=True
        yield err,a,int(np.sum(both[2*b.N:-SKEW])),int(np.sum(both[2*b.N:-SKEW]))+SKEW


def readings(values,mask,hz,split,bump):
    x=values*mask
    q=x*x
    start=float(np.mean(q[K-b.N:K])**.5+bump)
    y=monitor.state(q[K:],b.RATE,start*start)
    assert y.min()>=0
    n=round(b.RATE/hz)
    fast=s.rolling(q,n)[K-n+1:]
    assert len(y)==len(fast)==split+4*b.N
    return dict(open_A=start,before_second_A=float(y[split-1]**.5),
                fast_peak_A=float(np.max(fast)**.5),slow_first_A=float(np.max(y[:split])**.5),
                slow_second_A=float(np.max(y[split:])**.5))


def run(folder,line,period,steps,verify):
    samples,hz,control,prior,deps,name,stamp=signals(folder,line,period,steps)
    sources=[*deps,win.RESULT,Path(__file__),*[Path(m.__file__) for m in (s,monitor,b,win,offline,onset,choice.energy)]]
    signature={p.name:sha(p)for p in sources}
    assert len(signature)==len(sources)
    split=period*b.RATE//1000
    selected={q['label']:q['gain']for q in read(win.RESULT)['options']if q['label'] in LABELS}
    assert len(selected)==4 and selected['CB349']==win.GAIN
    spans=[dict(min_V=float(min(ref)),max_V=float(max(ref)))for _,_,ref in samples]
    assert all(r['min_V']<-.1<.1<r['max_V']for r in spans)
    window=[list(masks(a[2])) for a in samples]
    count=[]
    for i,err in enumerate(ERRORS):
        count.append(dict(uncertainty_V=err,ambiguous_interior=[w[i][2]for w in window],
                          ambiguous_or_end=[w[i][3]for w in window]))
    report={}
    comparison=None
    for key,gain,bump in [('check',win.GAIN,0.)]+[(k,g,b.SPREAD)for k,g in selected.items()]:
        values=[abs(v)*(1+gain)/s.SHUNT+win.DELTA for _,v,_ in samples]
        def maxima(z):
            return {k:max(y[k]for y in z)for k in KEYS}
        fixed=[]
        for shift in range(-SKEW,SKEW+1):
            results=[]
            for p,(t,v,ref)in enumerate(samples):
                sign=np.interp(t-shift/s.RATE,t,ref)>=0
                for mask in (sign,~sign):
                    results.append(readings(values[p],mask,hz,split,bump))
            fixed.append(maxima(results))
        narrow=maxima([fixed[i]for i in (0,SKEW,-1)])
        full=maxima(fixed)
        absolute=[]
        for i,err in enumerate(ERRORS):
            y=maxima([readings(values[p],mask,hz,split,bump)for p in range(2)
                      for mask in window[p][i][1]])
            previous=absolute[-1]['maxima']if absolute else full
            assert all(y[k]>=previous[k]-1.e-10 for k in KEYS)
            absolute.append(dict(reference_error_V=err,maxima=y,
                over_reference=[k for k,lim in win.LIMITS.items()if y[k]>=lim],
                increase_A={k:y[k]-narrow[k]for k in KEYS}))
        if key=='check':
            residual=max(abs(narrow[k]-prior[k])for k in KEYS)
            if period==400:
                assert residual<1.e-7,(residual,narrow,prior)
            else:
                import phase_replay as replay
                comparison=replay.compare(folder,line,period,steps,read(win.SPACING),prior,narrow,win.LIMITS)
                assert comparison['current_sha256']==stamp
                print('shunt_phase.py archive',line,period,comparison['missed'],residual,flush=True)
        elif control:
            direct=control['comparison'][key]['maxima']
            assert max(abs(narrow[k]-direct[k]) for k in KEYS)<1.e-10
        report[key]=dict(gain=gain,extra_A=bump,original=narrow,by_shift=fixed,all_shifts=full,envelopes=absolute)
    assert signature=={p.name:sha(p)for p in sources}
    result=dict(inputs=signature,signal=name,cache_hash=stamp,line_V=line,steps=steps,period_ms=period,
        line_Hz=hz,rate_Hz=s.RATE,shifts=list(range(-SKEW,SKEW+1)),limits_A=win.LIMITS,
        reference=spans,direction=count,control_error_A=residual,results=report,
        method='Forward high readings only. Distinguish a fixed integer skew from independent uncertain assignment of every sample. Count the trailing eight assignments as unknown. Keep the nominal line-frequency window. The heater reference is the model voltage divided by 12. Its error trials do not represent the hardware input range or validate a recording. No change to the offline inverse reader.',
        release=False,operation_authorized=False,hardware_verified=False)
    if comparison:
        result['archive_check']=comparison
        result['inputs']['phase_replay.py']=sha(Path(replay.__file__))
        result['control_error_A']=max(map(abs,comparison['direct_difference_A'].values()))
        result['archive_error_A']=residual
    path=d.E/f'shunt-phase-{line}-{period}-{steps}.json'
    if verify:assert read(path)==result
    else:path.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    x=report['RESI_solder']
    print('shunt_phase.py',line,period,steps,residual,[(round(q['maxima']['before_second_A']*1000,5),
      round(q['maxima']['slow_second_A']*1000,5))for q in x['envelopes']],flush=True)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        if arg!='--check':run(Path(sys.argv[1]),*map(int,arg.split(':')),'--check'in sys.argv)
