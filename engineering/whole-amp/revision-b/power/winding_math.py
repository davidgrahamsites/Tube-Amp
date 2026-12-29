"""Integrate piecewise-linear transformer branch currents. No empirical temperature model."""
import numpy as np


def window(t,i,a,b):
    assert t[0]<=a<b<=t[-1]+1e-10
    lo=np.searchsorted(t,a,'right')
    hi=np.searchsorted(t,b,'left')
    return np.r_[a,t[lo:hi],b],np.r_[np.interp(a,t,i),i[lo:hi],np.interp(b,t,i)]


def integral(t,i):
    # Exact squared-current integral between linearly joined samples.
    left,right=i[:-1],i[1:]
    return np.diff(t)*(left*left+left*right+right*right)/3.


def exposure(t,i,a,b,ohm):
    x,z=window(t,i,a,b)
    square=float(np.sum(integral(x,z),dtype=np.float64))
    check=float(np.trapezoid(z*z,x))
    assert check+1e-14>=square
    return dict(start_s=a,end_s=b,peak_A=float(np.max(np.abs(z))),A2s=square,rms_A=(square/(b-a))**.5,
               W=ohm*square/(b-a),J=ohm*square,trap_minus_linear_A2s=check-square)


def weighted(t,i,start,stop):
    seed=exposure(t,i,start-.1,start,1.)['rms_A']**2
    x,y=window(t,i,start,stop)
    # One-second state for i^2. Simpson quadrature on each actual time step.
    u=np.exp(x-start)
    g=u*y*y
    mid=np.sqrt(u[1:]*u[:-1])*(y[1:]+y[:-1])**2
    inc=np.diff(x)*(g[1:]+mid+g[:-1])/6.
    h=(seed+np.r_[0.,np.cumsum(inc)])/u
    assert np.min(h)>=0 and np.isfinite(h).all()
    return x,np.sqrt(h)


def cumulative_at(x,y,acc,times):
    # Integrate the partial last interval with its own slope.
    j=np.searchsorted(x,times,'right')-1
    assert j.min()>=0 and j.max()<len(x)
    a=y[j]
    b=np.interp(times,x,y)
    return acc[j]+(times-x[j])*(a*a+a*b+b*b)/3.


def period(t,i,start,end,hz):
    cycle=1./hz
    x,y=window(t,i,start-cycle,end)
    acc=np.r_[0.,np.cumsum(integral(x,y))]
    stamp=np.unique(np.r_[start,x[x>start],x[x<end-cycle]+cycle,end])
    stamp=stamp[(stamp>=start)&(stamp<=end)]
    lo=np.maximum(stamp-cycle,x[0])
    val=(cumulative_at(x,y,acc,stamp)-cumulative_at(x,y,acc,lo))/cycle
    assert val.min()>-1.e-11
    return stamp,np.sqrt(np.maximum(0,val))


def peak(t,values,from_s,until_s):
    ids=np.flatnonzero((t>=from_s)&(t<=until_s))
    p=ids[np.argmax(values[ids])]
    return dict(time_s=float(t[p]),peak_A=float(values[p]))


def tests():
    for n in (128,256,512):
        t=np.linspace(0,1.1,1100*n+1)
        for amp in (0.,-.275,1.8):
            y=np.full_like(t,amp)
            assert abs(exposure(t,y,.31,.78123,5.)['J']-5.*(.78123-.31)*amp**2)<1.e-12
            for vec in [weighted(t,y,.3,1.1)[1],period(t,y,.3,1.1,60.)[1]]:
                assert np.max(abs(vec-abs(amp)))<1.e-9
        assert abs(exposure(t,t,.23,.92,1.)['A2s']-(.92**3-.23**3)/3)<1.e-12
        y=np.sqrt(2.)*.275*np.cos(100*np.pi*t)
        assert np.max(abs(period(t,y,.3,1.1,50.)[1]-.275))<2e-7


if __name__=='__main__':tests()
