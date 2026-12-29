"""Apply two 100 ms overloads to one uninterrupted warm circuit. Retain all analog state."""
from pathlib import Path
import json
import sys
import numpy as np
import guard_burst as single
import repeat_sensor as monitor
from repeat_sensor import SENSOR
from rating_windows import read,sha,E,close

END=1.1
DURATION=.400
TARGETS=(132,220,242)


def case(folder,line,step):
    assert line in TARGETS and step in (64,128)
    original,nodes,prior=single.setup(folder,line,step)
    f=E/f'guard-burst-{line}-{step}.json'
    data=read(f)
    assert all(data[k]==v for k,v in prior.items())
    env=single.p.rated.one_line(original,'Vdrive_env ')
    assert env.split()[-2:] == ['.40004','1)'],env
    extended=env[:-1]+' .7 1 .70004 2 .8 2 .80004 1)'
    deck=single.p.parallel.change(original,env,extended)
    assert deck.replace(extended,env)==original
    deps=[f,Path(monitor.__file__),Path(single.__file__),Path(__file__),monitor.CAL,E/'pulse-limits.json']
    return deck,nodes,dict(line_V=line,hz=prior['hz'],steps=step,hardware_verified=False,release=False,
        single=prior['fixture'],fixture=single.p.fixture_hash(deck),hashes={p.name:sha(p) for p in deps},
        overload_start_s=[.3,.7],end_s=END,period_s=DURATION,input_mVpk=prior['input_mVpk'],
        scope='Two consecutive bursts on one warm 8 ohm transient. No reset between commands. Compare the continuous record with a duplicated first block at the monitor. No current trip is applied to the circuit. No duty limit or winding temperature established.')


def point(y,time,mask):
    x=np.flatnonzero(mask)
    j=x[np.argmax(y[x])]
    return dict(peak_A=float(np.sqrt(y[j])),time_s=float(time[j]))


def detector(t,w):
    grid=np.arange(round(END/SENSOR.STEP)+1)*SENSOR.STEP
    samples=SENSOR.adc_samples(grid,np.interp(grid,t,w['htct']),np.interp(grid,t,w['heater'])/12.)
    rate=SENSOR.RATE
    n=rate//10
    c=read(monitor.CAL)
    assert rate==32000 and c['selected']['threshold_A']==.275
    rows=[]
    for phase,(times,volts,ref) in enumerate(samples):
        assert len(volts)==11*n and abs(times[3*n]-.3-phase*.5/rate)<1.e-11
        for skew in (-SENSOR.PHASE_SKEW,0.,SENSOR.PHASE_SKEW):
            arms=np.interp(times-skew,times,ref)>=0
            for corner,measured in monitor.trials(volts,c).items():
                for half,mask in enumerate((arms,~arms)):
                    x=(mask*measured)**2
                    start=float(x[2*n:3*n].mean())
                    a=x[3*n:7*n]
                    b=x[7*n:]
                    assert len(a)==len(b)==4*n
                    stamp=times[3*n:]
                    elapsed=np.arange(8*n)/rate
                    first=elapsed<.4
                    def response(y):
                        h=monitor.state(y,rate,start)
                        crossings=np.flatnonzero(h>=.275**2)
                        close(h[0],np.exp(-1./rate)*start-np.expm1(-1./rate)*y[0],1.e-12)
                        # Recompute both blocks with the final state of block one as the start of block two.
                        left=monitor.state(y[:4*n],rate,start)
                        right=monitor.state(y[4*n:],rate,left[-1])
                        assert np.max(abs(h-np.r_[left,right]))<1.e-11
                        return dict(first=point(h,stamp,first),second=point(h,stamp,~first),end_A=float(h[-1]**.5),
                           first_crossing_s=float(stamp[crossings[0]]) if len(crossings) else None,
                           elapsed_s=float(elapsed[crossings[0]]) if len(crossings) else None)
                    actual=response(np.r_[a,b])
                    copied=response(np.r_[a,a])
                    assert actual['first']==copied['first']
                    rows.append(dict(phase=phase,skew_s=skew,corner=corner,half=half,initial_A=start**.5,
                        first_rms_A=float(np.sqrt(np.mean(a))),second_rms_A=float(np.sqrt(np.mean(b))),
                        actual=actual,copied=copied))
    assert len(rows)==48
    return rows


def limits(t,w):
    result=[]
    for k in (2,3,4,6,7,8,10):
        q=single.b.capture(t,w,k,90.52235)
        z=single.pw.segment(t,w,k/10,(k+1)/10)
        close(q['b_main']['mean'],z['Bplus_V'])
        close(q['bias_grid']['mean'],z['bias_grid_V'])
        data={name:q[name] for name in ('total_ac_W','fundamental_W','harm2to10_pct','bias_out','speaker')}
        data.update(electrodes=z,feed_W=max(q[leg]['screen_R_W']['mean'] for leg in 'ab'))
        result.append(data)
    return result


def output(line,step):
    return E/f'guard-double-{line}-{step}.json'


def run(folder,line,step,preview):
    deck,nodes,meta=case(folder,line,step)
    if preview:return meta['fixture']
    f=output(line,step)
    if f.exists():
        q=read(f)
        assert all(q[k]==v for k,v in meta.items())
        return q
    print('double_burst.py',line,step,meta['fixture'],flush=True)
    t,w=single.p.rated.run_transient(deck,nodes,END,step,END)
    assert t[0]<1.e-6 and abs(t[-1]-END)<1.e-9 and np.all(np.diff(t)>0)
    assert all(len(v)==len(t) and np.isfinite(v).all() for v in w.values())
    assert max(np.diff(t))<=1.0001/(1000*step)
    x=[.05,.15,.299,.35,.401,.699,.75,.801,1.099]
    assert np.allclose(np.interp(x,t,w['envelope']),[0,1,1,2,1,1,2,1,1])
    assert max(abs(np.maximum(w['b_screen']-10,0)-78.4*w['fallback_ma']))<.001
    z=dict(**meta,samples=len(t),latest_s=float(t[-1]),windows=limits(t,w),detector=detector(t,w),
       highest_shunt_A=float(max(max(abs(w['sense_'+leg])) for leg in 'ab')))
    tmp=f.with_suffix('.pending')
    tmp.write_text(json.dumps(z,indent=1,allow_nan=False)+'\n')
    tmp.replace(f)
    return z


if __name__=='__main__':
    for spec in sys.argv[2:]:
        line,step=map(int,spec.rstrip('P').split(':'))
        r=run(Path(sys.argv[1]),line,step,spec.endswith('P'))
        if isinstance(r,str):print(spec,r)
        else:print(spec,r['samples'],r['windows'][4]['fundamental_W'],len(r['detector']))
