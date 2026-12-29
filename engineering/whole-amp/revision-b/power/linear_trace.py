"""Integrate linear segments in elapsed time. Include interior peaks of a moving mean."""
import numpy as np


def window(t,v,start,stop,width=.1):
    """Find the maximum moving average ending in [start,stop]."""
    assert 0<width and t[0]<=start-width and start<stop<=t[-1]+1e-10
    assert t.shape==v.shape and np.isfinite(v).all() and np.all(np.diff(t)>0)
    stop=min(stop,t[-1])
    dt=np.diff(t)
    slope=np.diff(v)/dt
    F=np.r_[0.,np.cumsum(.5*(v[:-1]+v[1:])*dt)]
    def integral(x):
        j=np.clip(np.searchsorted(t,x,side='right')-1,0,len(t)-2)
        u=x-t[j]
        return F[j]+u*(v[j]+.5*u*slope[j])
    # The derivative of the integral is v(x)-v(x-width). Its zeros between
    # successive knots are linear. Only positive to negative crossings can be maxima.
    shift=t+width
    a=np.union1d(t[(t>start)&(t<stop)],shift[(shift>start)&(shift<stop)])
    x=np.r_[start,a,stop]
    d=np.interp(x,t,v)-np.interp(x-width,t,v)
    j=np.flatnonzero((d[:-1]>0)&(d[1:]<0))
    roots=x[j]+np.diff(x)[j]*d[j]/(d[j]-d[j+1])
    # Include flat tops, boundaries and exact zeros.
    points=np.r_[start,stop,x[d==0],roots]
    avg=(integral(points)-integral(points-width))/width
    k=int(np.argmax(avg))
    return dict(mean=float(avg[k]),end_s=float(points[k]),width_s=width)


def exceed(t,v,cut):
    """Positive duration and integrated excess above a cut for a linear trace."""
    y=v-cut
    dt=np.diff(t)
    a=y[:-1]
    b=y[1:]
    m=np.maximum(a,b)
    n=np.minimum(a,b)
    f=(n>0).astype(float)
    j=(n<=0)&(m>0)
    f[j]=m[j]/(m[j]-n[j])
    return dict(seconds=float(np.sum(f*dt)),excess=float(np.sum(f*dt*(m+np.maximum(n,0))*.5)))


def self_test():
    import math
    # Unequal spacing and a maximum strictly inside a segment.
    t=np.array([0.,.01,.49,.5,.511,.8,1.])
    v=2*np.minimum(t,1-t)
    a=window(t,v,.2,.9,.2)
    assert math.isclose(a['mean'],.9) and math.isclose(a['end_s'],.6)
    b=exceed(t,v,.75)
    assert math.isclose(b['seconds'],.25) and math.isclose(b['excess'],.03125)
    for z in (-.2,0.,.5):
        assert abs(window(t,v*0+z,.2,.9)['mean']-z)<1e-10
    assert abs(window(t,t,.3,1.)['mean']-.95)<1e-10
    assert abs(window(t,-t,.3,1.)['mean']+.25)<1e-10
    assert exceed(t,v,2)==dict(seconds=0.,excess=0.)


if __name__=='__main__':
    self_test()
