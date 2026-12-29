"""Bound stored 32 kS/s post-filter winding data. No instruments or live controls."""
import math
import numpy as np

RATE=32000
FULL=.300
LSB=FULL/(2**23)
SHUNT=.100
GAIN=.02
OFFSET=.000100
SKEW=8
FAST=.450
SLOW=.275


def inputs(code):
    """Invert the calibrated gain and offset interval for signed ADC integers."""
    if code.ndim!=1 or code.dtype.kind!='i' or np.any(code<=-2**23) or np.any(code>=2**23-1):
        raise ValueError('Reject clipped or noninteger data')
    v=np.abs(code.astype(float))*LSB
    e=OFFSET+LSB*.5
    return np.maximum(0.,(v-e)/(1.+GAIN)/SHUNT),(v+e)/(1.-GAIN)/SHUNT


def assign(ref,uncertainty):
    """Bound both possible sign assignments over every allowed timing shift."""
    if not np.isfinite(ref).all() or not math.isfinite(uncertainty) or uncertainty<=0:
        raise ValueError('Bound the heater reference at its recorded input')
    window=np.lib.stride_tricks.sliding_window_view(ref,2*SKEW+1)
    minimum=window.min(axis=1)-uncertainty
    maximum=window.max(axis=1)+uncertainty
    if not np.any(minimum>0) or not np.any(maximum<0):raise ValueError('No reliable phase reversal')
    return ((minimum>=0,maximum>=0),(maximum<0,minimum<0))


def fast(x,n):
    s=np.r_[0.,np.cumsum(x**2,dtype=float)]
    return np.sqrt(np.maximum(0.,(s[n:]-s[:-n])/n))


def slow(x,initial):
    """A one-second first-order filter in squared amperes with a saved starting bound."""
    a=-np.expm1(-1./RATE)
    z=float(initial)**2
    y=np.empty(len(x))
    for i,u in enumerate(x*x):
        z+=a*(u-z)
        y[i]=z
    return np.sqrt(y)


def compare(a,b,limit,start):
    if not (len(a)==len(b) and len(a)>0 and np.all(a<=b+1.e-10)):raise ValueError('Invalid envelope')
    lower=float(max(a))
    upper=float(max(b))
    def cross(x):
        j=np.flatnonzero(x>=limit)
        return int(j[0]+start) if j.size else None
    return dict(limit_A=limit,peak_range_A=[lower,upper],
              earliest_possible_index=cross(b),forced_by_index=cross(a),
              comparison='reached' if lower>=limit else 'unresolved' if upper>=limit else 'below')


def histories(code,ref,hz,uncertainty,state):
    """State is defined just before the first sample used for the thermal calculation."""
    if len(ref)!=len(code) or hz not in (50,60) or len(code)<2*SKEW+RATE//10:
        raise ValueError('Require synchronized records and a full analysis interval')
    if len(state)!=2 or any(len(a)!=2 or not (0<=a[0]<=a[1]<=5) for a in state):
        raise ValueError('Provide two opening filter intervals in A')
    u,v=inputs(code)
    lo,hi=u[SKEW:-SKEW],v[SKEW:-SKEW]
    masks=assign(ref,uncertainty)
    cycle=round(RATE/hz)
    results=[]
    for (certain,possible),(a,b) in zip(masks,state,strict=True):
        low,high=certain*lo,possible*hi
        results.append((fast(low,cycle),fast(high,cycle),slow(low,a),slow(high,b)))
    return results,cycle,int(np.count_nonzero(masks[0][1]&masks[1][1]))


def summary(records,cycle,uncertain):
    bounds=[np.maximum(a,b) for a,b in zip(*records,strict=True)]
    return dict(complete_samples=len(bounds[2]),fast_samples=cycle,first_index=SKEW,
       uncertain_direction=uncertain,
       fast=compare(*bounds[:2],FAST,SKEW+cycle-1),slow=compare(*bounds[2:],SLOW,SKEW),
       recorded_rate_Hz=RATE,release=False,operation_authorized=False,hardware_verified=False)


def evaluate(code,ref,hz,uncertainty,state):
    return summary(*histories(code,ref,hz,uncertainty,state))
