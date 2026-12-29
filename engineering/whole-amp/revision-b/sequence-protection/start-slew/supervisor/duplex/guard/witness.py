"""Compare the original guard midpoint against a separately powered 2.5 V reference."""
from itertools import product
from math import pi,exp,prod
S=(-1,1)

def evaluate():
    result={}
    # Midpoint is buffered. Window amps compare through a gain of 11.
    for name,top in [('low',14750.),('high',14050.)]:
        worst=dict(healthy=10.,trip=10.)
        n=0
        for a,b,c,d,e,f,h,i,j,k,m,z,g,q in product(S,repeat=14):
            n+=1
            rt=4990*(1+a*.0025)
            rb=4990*(1+b*.0025)
            private=2.048*(1+c*.002)
            def center(ratio):
                return (private*ratio/rt+d*100e-9)/(1/rt+1/rb)+e*.0001
            t=top*(1+f*.001)
            u=10000*(1+h*.001)
            threshold=(2.5*(1+i*.002)/t+j*100e-9)/(1/t+1/u)+k*.0001
            gain=1+10000*(1+m*.0025)/(1000*(1+z*.0025))
            # Combined error of amplifier offset, feedback bias and comparator.
            err=g*.0001+q*25e-9*10025/gain
            pol=1 if name=='low' else -1
            healthy=pol*(center(1)-threshold+err)-.030/gain
            trip=-pol*(center(1-.03*pol)-threshold+err)-.030/gain
            worst['healthy']=min(worst['healthy'],healthy)
            worst['trip']=min(worst['trip'],trip)
        assert min(worst.values())>0
        # 100 pF at half reference, unity buffer and gain amplifier. One MHz per section.
        # Bound the applied private reference change by 31 mV at its buffered half tap.
        tau=(.251,1/(2*pi),11.051/(2*pi))
        def residual(t):
            return .031*sum(exp(-t/u)*prod(u/(u-v)for v in tau if v!=u) for u in tau)
        a,b=0,40
        for _ in range(48):
            c=(a+b)/2
            if residual(c)>worst['trip']:a=c
            else:b=c
        assert b<5.1
        result[name]=dict(corners=n,top_ohm=top,step_us=b,**worst)
    # Both references drifting together preserve the ratio. The coarse watch also misses.
    cm=1.024*.97
    assert .949104+.020 < cm < 1.112509-.020
    assert (cm-2.5*.97/2.475)*11>.020 and (2.5*.97/2.405-cm)*11>.020
    result['shared_drift_missed']=True
    return result
