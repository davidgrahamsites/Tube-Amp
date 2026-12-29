"""Compare the two sampled half-cycle channels with individual physical winding segments."""
import numpy as np
from double_burst import SENSOR as s,monitor,read,END

SLOW=.275
FAST=.450
RATE=s.RATE


def channels(t,x,hz):
    """Use the unchanged input filter, converter, phase assignments and tolerance cases."""
    grid=np.arange(round(END/s.STEP)+1)*s.STEP
    acq=s.adc_samples(grid,np.interp(grid,t,x['htct']),np.interp(grid,t,x['heater'])/12.)
    c=read(monitor.CAL)
    assert RATE==32000 and c['selected']['threshold_A']==SLOW and s.FAST_A==FAST
    for phase,(times,v,ref) in enumerate(acq):
        for skew in (-s.PHASE_SKEW,0.,s.PHASE_SKEW):
            arms=np.interp(times-skew,times,ref)>=0
            for corner,y in monitor.trials(v,c).items():
                for half,mask in enumerate((arms,~arms)):
                    sq=(mask*y)**2
                    seed=float(np.mean(sq[2*RATE//10:3*RATE//10]))
                    slow=monitor.state(sq[3*RATE//10:],RATE,seed)**.5
                    unit=round(RATE/hz)
                    fast=np.sqrt(np.maximum(0,s.rolling(sq,unit)[3*RATE//10-unit+1:]))
                    meta=dict(phase=phase,skew_s=skew,corner=corner,half=half,initial_A=seed**.5)
                    z=times[3*RATE//10:]
                    assert len(z)==len(slow)==len(fast) and 8*RATE//10==len(z)
                    assert abs(fast[0]**2-sq[3*RATE//10-unit+1:3*RATE//10+1].mean())<1.e-12
                    yield z,slow,fast,meta


def result(time,data,limit):
    ids=np.flatnonzero(data>=limit)
    j=4*RATE//10
    return dict(first_peak_A=float(data[:j].max()),second_peak_A=float(data[j:].max()),
      peak_A=float(data.max()),time_s=float(time[data.argmax()]),
      crossed_s=None if not len(ids) else float(time[ids[0]]))


def differences(stamp,proxy,physical):
    """Compare peak magnitudes separately. Evaluate error on the same timeline as well."""
    u,x=physical
    v=np.interp(stamp,u,x)
    delta=proxy-v
    return dict(physical_max_A=float(x.max()),max_difference_A=float(proxy.max()-x.max()),
        error_min_A=float(delta.min()),error_max_A=float(delta.max()),
        error_at_physical_peak_A=float(np.interp(u[x.argmax()],stamp,proxy)-x.max()))


def assess(t,x,meta,truth,original,axis):
    prior={(r['phase'],r['skew_s'],r['corner'],r['half']):r['actual'] for r in original}
    out=[]
    curves={}
    # Positive heater selects the tapped A side. Both sections conduct its pulse.
    for z,slow,fast,p in channels(t,x,meta['line_hz']):
        h=p['half']
        select=('Ra','Rt') if not h else ('Rb',)
        match=prior[p['phase'],p['skew_s'],p['corner'],h]
        slow_row=result(z,slow,SLOW)
        fast_row=result(z,fast,FAST)
        delta=max(abs(match[tag]['peak_A']-slow_row[tag+'_peak_A'])for tag in ('first','second'))
        q=dict(**p,slow=slow_row,fast=fast_row,archived_128_delta_A=delta,
               vs_branch={k:dict(slow=differences(z,slow,truth[k]['slow']),
                                 fast=differences(z,fast,truth[k]['fast'])) for k in select})
        if p['skew_s']==0 and p['phase']==0 and p['corner'] in ('nominal','high','low'):
            curves[p['corner']+'_'+str(h)]=np.interp(axis,z,slow).round(9).tolist()
        out.append(q)
    assert len(out)==len(prior)==48 and len(curves)==6
    stats={}
    for name in monitor.CORNERS:
        rows=[q for q in out if q['corner']==name]
        assert len(rows)==12
        for field in ('slow','fast'):
            stats[name+'_'+field]=dict(first_A=max(q[field]['first_peak_A'] for q in rows),
                second_A=max(q[field]['second_peak_A'] for q in rows),
                max_128_difference_A=max(q['archived_128_delta_A'] for q in rows) if field=='slow' else None,
                hits=sum(q[field]['crossed_s'] is not None for q in rows),
                timings=sum(any(q[field]['crossed_s'] is not None for q in rows if q['phase']==phase and
                         q['skew_s']==skew) for phase in [0,1]for skew in [-s.PHASE_SKEW,0.,s.PHASE_SKEW]))
    return dict(stats=stats,rows=out,slow_history_A=curves)
