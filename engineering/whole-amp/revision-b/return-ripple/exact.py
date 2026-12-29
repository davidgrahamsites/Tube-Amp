"""Separate time-domain check for an exactly balanced pair. No receiver current at symmetry."""
from math import cos, exp, sin, sqrt


def transition(r, t):
    # Dimensionless state is [i, v / Z0]. Time uses seconds times omega0.
    d = r/2
    w = sqrt(1-d*d)
    m = exp(-d*t)
    c, s = m*cos(w*t), m*sin(w*t)/w
    return (c-d*s, -s, s, c+d*s)


def response(leg, frequency, rail, rise):
    z = sqrt(leg.L / leg.C)
    r = leg.R / z
    tau = sqrt(leg.L * leg.C)
    h, tr = .5/(frequency*tau), rise/tau
    u = rail/(2*z)
    assert 0 < tr < h and 0 < r < 2

    def propagate(x, t, start, slope):
        # A particular solution during a ramp is [slope, input - r*slope].
        a,b,c,d = transition(r, t)
        i, v = x[0]-slope, x[1]-(start-r*slope)
        return a*i+b*v+slope, c*i+d*v+start+slope*t-r*slope

    def ramp(x,t):
        return propagate(x,t,-u,2*u/tr)

    def high(x,t):
        return propagate(x,t,u,0.)

    # Equal positive and negative half cycles give x(h) = -x(0) after removing DC.
    y, w = high(ramp((0.,0.),tr),h-tr)
    a,b,c,d = transition(r,h)
    det = (1+a)*(1+d)-b*c
    x0 = ((b*w-(1+d)*y)/det,(c*y-(1+a)*w)/det)
    x1 = ramp(x0,tr)
    x2 = high(x1,h-tr)
    assert max(abs(x0[j]+x2[j]) for j in (0,1)) < 2e-11

    def rms(n):
        def energy(fun,x,length):
            def val(j):
                return fun(x,length*j/n)[0]**2
            return length/(3*n)*(val(0)+val(n)+sum((4 if j%2 else 2)*val(j) for j in range(1,n)))
        return sqrt((energy(ramp,x0,tr)+energy(high,x1,h-tr))/h)

    # The current bottoms during the rising edge. Check that it rises across the flat top.
    lo, hi = 0., tr
    for _ in range(46):
        t = .5*(lo+hi)
        i, v = ramp(x0,t)
        if u*(2*t/tr-1)-r*i-v > 0:
            hi = t
        else:
            lo = t
    peak = abs(ramp(x0,.5*(lo+hi))[0])
    flat = [high(x1,(h-tr)*n/32) for n in range(33)]
    assert min(u-r*i-v for i,v in flat)>0 and max(abs(i) for i,v in flat) <= peak
    a,b = rms(256),rms(512)
    assert abs(a-b) < 2e-9
    return dict(leg_rms_A=b, peak_A=peak, peak_to_peak_A=2*peak,
                triangular_pp_A=rail/(4*frequency*leg.L), refinement_A=abs(a-b))
