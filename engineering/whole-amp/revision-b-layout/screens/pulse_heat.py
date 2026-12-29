"""Reduce every saved pulse and continuous rolling intervals. Use signed electrode products."""
from dataclasses import dataclass
import numpy as np

import intervals as win


@dataclass
class Electrode:
    a: np.ndarray
    s: np.ndarray
    g: np.ndarray
    k: np.ndarray
    sense: np.ndarray
    wire: np.ndarray
    feed: np.ndarray
    steer: np.ndarray
    stopper: np.ndarray


def signals(capture,k,x=None):
    def value(channel):
        y=capture[channel]
        if x is None:
            return y
        return np.interp(x,capture['time'],y)
    def read(label): return value('v('+label+')')
    cath=read('k_'+k)
    plate,screen,grid=[read(node+k) for node in ('ot_p','el34_s','el34_g')]
    return Electrode(plate-cath,screen-cath,grid-cath,cath,read('sense_'+k),
        (read('p'+k+'_w')-plate)/90.52235,(read('screen_limited')-screen)/1874,
        value('@dsteer'+k+'[id]'),(read('grid_'+k+'_feed')-grid)/1500)


def powers(e,analyze):
    plate,screen,grid=analyze(e.a,e.s,e.g)
    cath=plate+screen+grid
    drop=e.k-e.sense
    return dict(plate_W=e.a*plate,screen_W=e.s*screen,grid_W=e.g*grid,cathode_A=cath,
           plate_terminal_W=e.a*e.wire,screen_terminal_W=e.s*(e.feed-e.steer),
           steering_W=e.s*e.steer,feed_W=1874*e.feed**2,limiter_W=np.clip(drop/22,0,.125)*drop,
           grid_stopper_W=1500*e.stopper**2,grid_A=grid,shunt_W=e.sense**2,
           shunt_A=e.sense,bypass_A=e.sense-drop/100000-np.clip(drop/22,0,.125))


def probe(t,y):
    """Basic descriptive values. Retain the biased arithmetic sample mean as a negative control."""
    duration=float(t[-1]-t[0])
    return dict(mean=float(np.trapezoid(y,t)/duration),rms=float(np.sqrt(np.trapezoid(y*y,t)/duration)),
                lo=float(min(y)),hi=float(max(y)),peak_at_s=float(t[np.argmax(y)]),
                naive_mean=float(np.mean(y)))


# Widths include a fraction of one 1 kHz cycle, whole audio cycles, and line periods.
SPANS_MS=(.1,.25,.5,1,2,5,10,20,50,100,150,200)
LIMITS={'screen_W':8.,'plate_W':25.,'feed_W':20.,'cathode_A':.150}


def check_field(t,y,name):
    if name in LIMITS:
        spans=SPANS_MS
    elif name in ('plate_terminal_W','screen_terminal_W','steering_W','limiter_W','shunt_W','grid_A'):
        spans=(1,20,100,200)
    else:
        spans=(100,)
    records={str(ms):win.rolling(t,y,ms/1000) for ms in spans}
    out=dict(summary=probe(t,y),milliseconds=records)
    if name in LIMITS:
        limit=LIMITS[name]
        out['pulses']=win.event(t,y-limit)
        out['any_duration']={str(ms):win.excess(t,y,limit,ms/1000,records.get(str(ms)))
                             for ms in (0,1,2,5,10,20,50,100)}
        out['maximum_duration']=win.bracket(t,y,limit,out['any_duration'])
    # Report the contracted .700 to .900 s range separately from the entire saved trace.
    aligned=t>.7
    length=np.r_[.7,t[aligned]]
    samples=np.r_[np.interp(.7,t,y),y[aligned]]
    out['central_100ms']=win.rolling(length,samples,.100)
    out['central_mean']=float(np.trapezoid(samples,length)/.200)
    assert out['central_100ms']['high']<=records['100']['high']+1.e-9
    return out


def side(capture,k,model):
    t=capture['time']
    e=signals(capture,k)
    w=powers(e,model.currents)
    rows={name:check_field(t,y,name) for name,y in w.items() if name!='bypass_A'}
    rows['bypass_A']=probe(t,w['bypass_A'])
    events={name:win.event(t,z) for name,z in {
        'limiter':e.k-e.sense-2.75,'grid_positive':e.g,'grid_conducting':e.g+1,
        'grid_below_minus100':-100-e.g,'plate_below100':100-e.a,'plate_below250':250-e.a,
        'steering_above_1uA':e.steer-1e-6}.items()}
    extrema={label:[float(min(x)),float(max(x))] for label,x in {
        'limiter_drop_V':e.k-e.sense,'grid_V':e.g,'plate_V':e.a,'screen_V':e.s,
        'feed_A':e.feed,'steer_A':e.steer,'cathode_V':e.k}.items()}
    # Preserve all 200 aligned cycle counts, extrema and their indices in compact form.
    cycles={}
    x=np.linspace(.7,.9,201)
    for name,q in w.items():
        integrals=win.evaluate(t,q,win.area(t,q),x)
        means=np.diff(integrals)/np.diff(x)
        assert len(means)==200
        cycles[name]=dict(min=float(min(means)),max=float(max(means)),
                  low_start_s=float(x[np.argmin(means)]),high_start_s=float(x[np.argmax(means)]),
                  above_limit=int(np.sum(means>LIMITS[name])) if name in LIMITS else None,
                  first_100ms=float(np.mean(means[:100])),last_100ms=float(np.mean(means[100:])))
        if name!='bypass_A' and '1' in rows[name]['milliseconds']:
            span=rows[name]['milliseconds']['1']
            assert span['high']>=max(means)-1e-9 and span['low']<=min(means)+1e-9
    # Re-evaluate the nonlinear tube at each interpolated midpoint. Hold the
    # neighboring voltages on the linear interpolation of their two samples.
    mid=lambda v: .5*(v[:-1]+v[1:])
    a,s,g=mid(e.a),mid(e.s),mid(e.g)
    ia,i2,i1=model.currents(a,s,g)
    split=np.empty(2*len(t)-1)
    split[::2],split[1::2]=t,mid(t)
    assert np.min(np.diff(split))>0
    sensitivity={}
    for field,extra in [('screen_W',s*i2),('plate_W',a*ia),('cathode_A',ia+i2+i1)]:
        trial=np.empty_like(split)
        trial[::2],trial[1::2]=w[field],extra
        result=dict(max_100ms=win.rolling(split,trial,.1)['high'])
        limit=LIMITS[field]
        bracket=rows[field]['maximum_duration']
        if bracket is not None:
            bound=bracket['excluded_at_or_above']['floor_s']
            low,high=bound-4e-6,bound+4e-6
            audit=[win.excess(split,trial,limit,width) for width in (low,high)]
            if not (audit[0]['excess']>0 and audit[1]['excess']<=0):
                audit=[win.excess(split,trial,limit,width) for width in (0,.005)]
            result['maximum_duration']=win.bracket(split,trial,limit,dict(enumerate(audit)))
        else:
            assert np.max(trial)<=limit
        sensitivity[field]=result
    return dict(fields=rows,events=events,extrema=extrema,cycles=cycles,midpoint_check=sensitivity)


def sweep(capture,model):
    t=capture['time']
    assert t[0]<=.7 and abs(t[-1]-.9)<1e-9
    ans=dict(first_s=float(t[0]),last_s=float(t[-1]),samples=len(t),
        method='Piecewise linear sampled powers. Continuous start times. Leading captured samples included.',
        widths_ms=list(SPANS_MS),calculated_spans_ms=[0,1,2,5,10,20,50,100],hardware_verified=False,release=False)
    for side_name,k in (('V5','a'),('V6','b')):
        ans[side_name]=side(capture,k,model)
    return ans
