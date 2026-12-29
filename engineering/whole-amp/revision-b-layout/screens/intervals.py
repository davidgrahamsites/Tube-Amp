"""Continuous-time means and excursions for power interpolated linearly between samples."""
import numpy as np


def integral(t, y, a, b):
    """Independent integration on one pair of exact clipped edges."""
    i,j=np.searchsorted(t,a,side='right'),np.searchsorted(t,b,side='left')
    assert t[0]-1e-12<=a<=b<=t[-1]+1e-12
    z=np.r_[a,t[i:j],b]
    values=np.r_[np.interp(a,t,y),y[i:j],np.interp(b,t,y)]
    return float(np.trapezoid(values,z))


def area(t,y):
    return np.r_[0.,np.cumsum(np.diff(t)*.5*(y[1:]+y[:-1]))]


def evaluate(t,y,primitive,x):
    """Evaluate the primitive. The last partial sample interval has a quadratic area."""
    k=np.clip(np.searchsorted(t,x,side='right')-1,0,len(t)-2)
    h=x-t[k]
    return primitive[k]+h*(y[k]+.5*h*(y[k+1]-y[k])/(t[k+1]-t[k]))


def rolling(t,y,width):
    """Include every valid start. Between merged knots the slope of a window integral is linear."""
    start,stop=t[0],t[-1]-width
    if not (width>0 and stop>=start-1.e-12):
        raise ValueError('Window outside the capture')
    if stop<=start+1.e-13:
        mean=integral(t,y,start,start+width)/width
        return dict(low=mean,high=mean,low_start_s=float(start),high_start_s=float(start),
                    span_s=width,turns=0,audit_error=0.)
    shifted=t-width
    knots=np.unique(np.r_[start,t[(start<t)&(t<stop)],shifted[(start<shifted)&(shifted<stop)],stop])
    speed=np.interp(knots+width,t,y)-np.interp(knots,t,y)
    u=integral(t,y,start,start+width)+area(knots,speed)
    a,b=speed[:-1],speed[1:]
    turns=((a<0)&(b>0))|((a>0)&(b<0))
    offset=np.diff(knots)[turns]*a[turns]/(a[turns]-b[turns])
    extrema=np.r_[u,u[:-1][turns]+.5*offset*a[turns]]
    s=np.r_[knots,knots[:-1][turns]+offset]
    low,high=int(np.argmin(extrema)),int(np.argmax(extrema))
    # Reintegrate at both extrema and the far edge without using the derivative.
    error=max(abs(integral(t,y,s[k],s[k]+width)-extrema[k]) for k in (low,high,len(knots)-1))/width
    assert error<=5e-9*max(1.,float(np.max(np.abs(y))))
    return dict(span_s=width,turns=len(offset),low=float(extrema[low]/width),
                low_start_s=float(s[low]),high=float(extrema[high]/width),
                high_start_s=float(s[high]),audit_error=float(error))


def crossings(t,y):
    """Endpoints, level crossings and boundaries of any flat segment on the level."""
    a,b=y[:-1],y[1:]
    k=((a<0)&(b>0))|((a>0)&(b<0))
    roots=t[:-1][k]-np.diff(t)[k]*a[k]/(b[k]-a[k])
    flat=y==0
    boundary=flat & ~(np.r_[False,flat[:-1]] & np.r_[flat[1:],False])
    return np.unique(np.r_[t[0],roots,t[boundary],t[-1]])


def excess(t,y,limit,minimum,edge=None):
    """Maximum integrated excess on ANY interval lasting at least minimum seconds."""
    if minimum<0 or t[-1]-t[0]<minimum-1e-12:
        raise ValueError('Invalid minimum duration')
    q=y-limit
    # At a free optimum the power at both interior endpoints equals the limit.
    # Include the two fixed endpoints and all roots before enforcing the duration.
    x=crossings(t,q)
    cumulative=evaluate(t,q,area(t,q),x)
    permitted=np.searchsorted(x,x-minimum,side='right')-1
    legal=np.flatnonzero(permitted>=0)
    minimum_prefix=np.minimum.accumulate(cumulative)
    best=-np.inf
    begin=end=None
    if len(legal):
        values=cumulative[legal]-minimum_prefix[permitted[legal]]
        j=int(legal[np.argmax(values)])
        i=int(np.argmin(cumulative[:permitted[j]+1]))
        best=float(cumulative[j]-cumulative[i])
        begin,end=float(x[i]),float(x[j])
    # The remaining boundary has exactly the minimum width, with the start still free.
    if minimum>0:
        if edge is None:
            edge=rolling(t,y,minimum)
        assert edge['span_s']==minimum
        value=(edge['high']-limit)*minimum
        if value>best:
            best=value
            begin,end=edge['high_start_s'],edge['high_start_s']+minimum
    assert end-begin>=minimum-1e-12
    check=integral(t,q,begin,end)
    assert abs(best-check)<1e-9
    return dict(floor_s=minimum,limit=limit,excess=best,start_s=begin,stop_s=end,
                span_s=end-begin,audit_error=abs(check-best))


def event(t,signal):
    """Pulse widths at every zero crossing. Edge pulses can be truncated."""
    x=crossings(t,signal)
    d=np.diff(x)
    on=np.interp(x[:-1]+.5*d,t,signal)>0
    # Flat zeros are never on. A single touch does not split a positive interval.
    starts=x[:-1][on & ~np.r_[False,on[:-1]]]
    stops=x[1:][on & ~np.r_[on[1:],False]]
    full=(starts>t[0])&(stops<t[-1])
    widths=(stops-starts)[full]
    total=float(np.sum(stops-starts))
    assert abs(total-np.sum(d[on]))<1e-10
    return dict(count=len(starts),full_pulses=len(widths),total_s=total,
              longest_s=float(max(stops-starts,default=0.)),
              min_complete_s=float(min(widths)) if len(widths) else None,
              max_complete_s=float(max(widths)) if len(widths) else None,
              on_at_start=bool(signal[0]>0),on_at_stop=bool(signal[-1]>0))


def bracket(t,y,limit,table):
    """Find the longest above-limit mean, to a one-microsecond bracket. A level alone is not a pulse rating."""
    rows=list(table.values())
    over=[r for r in rows if r['excess']>0.]
    if not over:
        return None
    lo=max(over,key=lambda r:r['floor_s'])
    bounded=[r for r in rows if r['excess']<=0.]
    if not bounded:
        raise ValueError('Provide a longer non-exceeding duration to bound this signal')
    hi=min(bounded,key=lambda r:r['floor_s'])
    while round(1e6*(hi['floor_s']-lo['floor_s']))>1:
        midpoint=(round(lo['floor_s']*1e6)+round(hi['floor_s']*1e6))//2
        test=excess(t,y,limit,midpoint/1e6)
        if test['excess']>0:
            lo=test
        else:
            hi=test
    assert lo['span_s']<=hi['floor_s']+1.e-12
    return dict(long_witness=lo,excluded_at_or_above=hi)
