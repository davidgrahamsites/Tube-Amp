"""Repeat measured *model ADC samples* through the one-second winding observer. No circuit restart."""
from pathlib import Path
import numpy as np
import playing_burst as burst
from rating_windows import read,sha

METER=burst.p.meters
SENSOR=METER.sensor
CAL=METER.SIM/'winding-calibration.json'
PERIODS=(.4,.8,1.2,2.,4.)
CORNERS=('earlier_bound','high','nominal','low')


def state(x,rate,initial):
    """One second filter. Return the unrooted history for one finite block."""
    return SENSOR.one_pole(x,1./rate,1.,initial)


def cycle(x,rate,initial,limit):
    """Use the exact periodic state for one repeated, held-input sequence."""
    assert np.isfinite(x).all() and x.ndim==1 and min(x)>=0 and rate>0 and initial>=0 and limit>0
    k=limit**2
    # State just before the first sample. Evaluate every sample, including the seam.
    memory=np.exp(-np.arange(1,len(x)+1)/rate)
    base=state(x,rate,0.)
    ratio=float(memory[-1])
    steady=base[-1]/(-np.expm1(-len(x)/rate))
    fixed=base+memory*steady
    assert abs(fixed[-1]-steady)<1e-10
    first=base+memory*initial
    def wave(n):return fixed+memory*((initial-steady)*ratio**n)
    idx=int(np.argmax(fixed))
    peak=float(np.sqrt(fixed[idx]))
    trip=None
    if max(first)>=k:
        n=0
    elif peak>limit and initial<steady:
        # Calculate the first repeated block with any sampled crossing.
        j=fixed>k
        y=np.max((fixed[j]-k)/(memory[j]*(steady-initial)))
        n=max(1,int(np.ceil(-np.log(y)*rate/len(x))))
        if max(wave(n))<k:n+=1
        if max(wave(n-1))>=k:n-=1
        assert n>0 and max(wave(n-1))<k<=max(wave(n))
    else:n=None
    if n is not None:
        m=first if n==0 else wave(n)
        sample=int(np.flatnonzero(m>=k)[0])
        trip=dict(burst=n+1,sample=sample,elapsed_s=(n*len(x)+sample)/rate)
    return dict(before_A=float(np.sqrt(initial)),periodic_start_A=float(np.sqrt(steady)),
        first_A=float(np.sqrt(max(first))),periodic_A=peak,peak_sample=idx,trip=trip)


def self_test():
    # Unequal duty and nonzero history. Compare closed form with direct sample recursion.
    r=200
    x=np.r_[np.full(20,.38**2),np.zeros(60)]
    d=np.exp(-1./r)
    for z,cut in ((0.,.17),(.05,.2),(.35**2,.25),(.2**2,.3)):
        row=cycle(x,r,z,cut)
        trip=None
        for b in range(100):
            peak=0.
            for i,u in enumerate(x):
                z=d*z+(1-d)*u
                peak=max(peak,float(np.sqrt(z)))
                if trip is None and z>=cut**2:trip=(b+1,i)
            if b==0:assert abs(row['first_A']-peak)<1e-12
        assert abs(row['periodic_A']-peak)<1e-12
        answer=(row['trip']['burst'],row['trip']['sample']) if row['trip'] else None
        assert answer==trip
    flat=cycle(np.full(r,.3**2),r,0.,.25)
    assert abs(flat['periodic_A']-.3)<1.e-12 and flat['trip']['burst']==2


def trials(volts,c):
    s=SENSOR
    assert (s.OFFSET_V,s.GAIN_ERROR,s.SHUNT,s.RATE)==(.0002,.025,.1,32000)
    assert c['gain_target']==.02 and c['offset_target_V']==.0001
    assert c['retained_shunt']=='WSK2512R1000BEA'
    half_lsb=s.ADC_FS/2/(2**23-1)
    current=abs(volts)/s.SHUNT
    actual=(c['offset_target_V']+half_lsb)/s.SHUNT
    earlier=((1+s.GAIN_ERROR)*current+(s.OFFSET_V+half_lsb)/s.SHUNT)*c['high_scale']
    top=(1+c['gain_target'])*current+actual
    base=np.maximum(0.,(1-c['gain_target'])*current-actual)
    assert np.all(earlier>=top) and np.all(top>=current) and np.all(current>=base)
    return dict(earlier_bound=earlier,high=top,nominal=current,low=base)


def sample(t,w):
    s=SENSOR
    grid=np.arange(round(.7/s.STEP)+1)*s.STEP
    ht=np.interp(grid,t,w['htct'])
    ref=np.interp(grid,t,w['heater'])/12
    return s.adc_samples(grid,ht,ref)


def recurring(times,ref,current,skew,phase,hz,threshold,periods):
    rate=SENSOR.RATE
    n=round(.1*rate)
    assert len(times)==len(current)==len(ref)==7*n
    assert abs(times[3*n]-.3-phase*.5/rate)<1e-11 and round(.1*hz)==.1*hz
    arms=np.interp(times-skew,times,ref)>=0
    rows=[]
    for half,mask in enumerate((arms,~arms)):
        sq=(mask*current)**2
        start=float(np.mean(sq[2*n:3*n]))
        play=sq[3*n:]
        assert len(play)==4*n
        for period in periods:
            count=round(period*10)-4
            assert abs((count+4)*.1-period)<1.e-10
            # The least extrapolation is the 400 ms case. The longer intervals test
            # sensitivity to copies of the first or last 100 ms normal-drive record.
            for fill in (('none',) if not count else ('before','late')):
                repeated=sq[2*n:3*n] if fill=='before' else sq[-n:]
                series=np.r_[play,np.tile(repeated,count)]
                out=cycle(series,rate,start,threshold)
                out.update(period_s=period,fill=fill,phase=phase,skew_s=skew,half=half)
                rows.append(out)
    return rows

def replay(t,w,report):
    c=read(CAL)
    limit=c['selected']['threshold_A']
    assert limit==.275
    hz=report['hz']
    records={k:[] for k in CORNERS}
    errors=[]
    for phase,(times,volt,ref) in enumerate(sample(t,w)):
        for corner,series in trials(volt,c).items():
            for skew in (-SENSOR.PHASE_SKEW,0.,SENSOR.PHASE_SKEW):
                rows=recurring(times,ref,series,skew,phase,hz,limit,PERIODS)
                if corner=='earlier_bound':
                    orig,=[z for z in report['detectors'] if z['phase']==phase and z['skew_s']==skew]
                    error=abs(orig['thermal']['peak_A']-max(p['first_A'] for p in rows if p['period_s']==.4))
                    errors.append(error)
                    assert error<1.e-10,error
                records[corner].extend(rows)
    assert len(errors)==6
    assert all(len(a)==108 for a in records.values())
    group=[]
    for key in CORNERS:
        for period in PERIODS:
            for fill in (('none',) if period==.4 else ('before','late')):
                rows=[z for z in records[key] if z['period_s']==period and z['fill']==fill]
                assert len(rows)==12
                settings={(z['phase'],z['skew_s']) for z in rows if z['trip']}
                when=[z['trip']['elapsed_s'] for z in rows if z['trip']]
                peak=max(rows,key=lambda z:z['periodic_A'])
                group.append(dict(corner=key,period_s=period,fill=fill,first_A=max(z['first_A'] for z in rows),
                   periodic_A=peak['periodic_A'],crossing_cases=len(settings),peak=peak,
                   first_s=min(when) if when else None,first_burst=min((z['trip']['burst'] for z in rows if z['trip']),default=None)))
    for a,b in zip(CORNERS,CORNERS[1:]):
        for p,q in zip(records[a],records[b],strict=True):
            assert p['first_A']+1.e-12>=q['first_A'] and p['periodic_A']+1.e-12>=q['periodic_A']
    return dict(samples=7*round(SENSOR.RATE*.1),limit_A=limit,
        step_s=1./SENSOR.RATE,history_s=1.,original_errors_A=errors,groups=group,
        calibration_sha256=sha(CAL),adapter_sha256=sha(Path(SENSOR.__file__)),periodic_count=sum(map(len,records.values())),
        scope='The one-second mathematical detector receives the captured 300–700 ms sequence again. Each repeated block contains 100 ms of doubled drive. Longer gaps repeat either the pre-event or last normal 100 ms after conversion. Time zero is the first doubled-drive command. Apply a constant half-sample ADC phase to absolute timestamps. The first crossing is a conditional sensitivity. This does not solve thermal, supply, audio or converter state across the seam. No power, trip adjustment or duty interval is approved.')


if __name__=='__main__':
    self_test()
    print('Verified one second recurrence and first crossing for held test sequences.')
