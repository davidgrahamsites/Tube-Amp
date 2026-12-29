"""Compare calibrated shunt budgets on the uninterrupted trace and a repeated detector input."""
from pathlib import Path
import json
import sys
import numpy as np
import shunt_limits as limits
import winding_precision as trial
from winding_precision import b,d,s,energy,monitor,read,sha

OFFSET=100.e-6


def propagate(cal,error,bump):
    # Copy only the second 400 ms record, including its recovery. Preserve the detector state.
    q=cal.values(error,OFFSET,bump)
    split=4*b.N
    elapsed=np.arange(1,split+1)/b.RATE
    retained=np.exp(-elapsed)
    pulse=q[:,split:]-q[:,split-1,None]*retained
    assert pulse.min()>-1.e-11
    periodic=pulse[:,-1]/(1-retained[-1])
    limit=pulse+periodic[:,None]*retained
    assert np.max(abs(limit[:,-1]-periodic))<1.e-12
    copy=pulse+q[:,-1,None]*retained
    first=np.max(q[:,:split])**.5
    second=np.max(q[:,split:])**.5
    final=float(np.max(limit)**.5)
    # Verify against 100 unrolled state transitions in the squared-current domain.
    state=q[:,-1]
    for _ in range(100):state=pulse[:,-1]+state*retained[-1]
    assert np.max(abs(state-periodic))<1.e-12
    return dict(first_A=float(first),second_A=float(second),third_copy_A=float(np.max(copy)**.5),
        periodic_A=final,periodic_margin_A=limits.SLOW-final,below_two=bool(max(first,second)<limits.SLOW),
        high_trip_timings=int((q.max(axis=1)>=limits.SLOW**2).reshape(6,2).any(axis=1).sum()),
        first_two_margin_A=float(limits.SLOW-max(first,second)))


def compare(folder,line,n):
    path=trial.check(line,n)
    precision=d.E/f'winding-precision-{line}-{n}.json'
    prec=read(precision)
    measured=read(path)
    meta,z,_,receipt=energy.signals(folder,line,n)
    assert measured['capture']==receipt and all(measured[k]==v for k,v in meta.items())
    assert prec['source'][path.name]==sha(path)
    assert limits.SLOW==trial.SLOW and limits.FAST==trial.FAST and s.SHUNT==.1
    grid=np.arange(round(d.END/s.STEP)+1)*s.STEP
    raw=s.adc_samples(grid,np.interp(grid,z['time'],z['htct']),np.interp(grid,z['time'],z['heater'])/12)
    a,res=b.build(raw)
    cal=read(monitor.CAL)
    rows=list(limits.offers(cal))
    for row in rows:
        for label,bump in [('nominal_opening',0),('high_opening',b.SPREAD),('low_opening',-b.SPREAD)]:
            q=propagate(a,row['gain'],bump)
            check=a.maxima(row['gain'],OFFSET,bump)
            assert abs(q['second_A']-check['second_A'])<1.e-11 and abs(q['first_A']-check['first_A'])<1.e-11
            row[label]=q
        assert row['low_opening']['second_A']<=row['nominal_opening']['second_A']<=row['high_opening']['second_A']
        assert row['prior']['prior_model_only']
    assert abs(rows[0]['nominal_opening']['second_A']-measured['detector']['stats']['high_slow']['second_A'])<1.e-10
    threshold=prec['critical_gain']['100']
    dt=limits.excursion(threshold['lower'])if threshold['status']=='bracketed'else None
    heat={k:f['segments']['Rctsense'] for k,f in measured['intervals'].items()}
    deps=[Path(__file__),Path(limits.__file__),limits.ADC,limits.BASE,Path(b.__file__),
         Path(trial.__file__),Path(energy.__file__),path,precision,monitor.CAL]
    result=dict(line=line,steps=n,capture=receipt,inputs={p.name:sha(p)for p in deps},
       shunt_ohms=.1,shunt_intervals=heat,ADC_rate=b.RATE,half_count_V=b.HALF_COUNT,
       gain_bound=threshold,current_temperature_crossover_K=dt,offer=rows,max_square_error_A2=res,
       high_opening_A=b.SPREAD,hardware_verified=False,release=False,
       method='Keep 275 mA slow and 450 mA fast. Bound the earlier CB-346 healthy cases and late response with the same positive filter argument as CB-349. The old timing check applies to its original waveform only. Evaluate the two later simulated overloads at every timing and the high indication corner. Repeat the already converted second block only for third and periodic estimates. No new physical overload simulated. Values are screening budgets. They do not qualify the independent analog path, the electronics, a transformer, a sense board or a shutdown.')
    dest=d.E/f'shunt-margin-{line}-{n}.json'
    if '--check'in sys.argv:assert read(dest)==result
    else:dest.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('shunt_choice.py',line,n,'dt',dt,[(r['label'],round(r['high_opening']['first_two_margin_A']*1.e6,2))for r in rows],flush=True)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        if not arg.startswith('--'):compare(Path(sys.argv[1]),*map(int,arg.split(':')))
