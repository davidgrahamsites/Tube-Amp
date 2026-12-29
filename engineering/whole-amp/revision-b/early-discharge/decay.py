"""Analytic two-rail decay. V, A, Ω, F, s. Positive voltage is relative to a known return."""
from math import exp, log, sqrt, hypot, isfinite, isclose
from dataclasses import dataclass


def rates(C, g, h, k):
    # g,h are shunt conductances. k is link conductance. Use the determinant for the small root.
    p, e = C
    a, b = (g+k)/p, (h+k)/e
    high = (a+b+hypot(a-b, 2*k/sqrt(p*e)))/2
    low = (g*h+(g+h)*k)/(p*e*high)
    assert high > low > 0
    return low, high


def final(g, h, k, j):
    d = g*h+(g+h)*k
    return (((h+k)*j[0]+k*j[1])/d, ((g+k)*j[1]+k*j[0])/d)


@dataclass(frozen=True)
class Modes:
    end: tuple
    rate: tuple
    a: tuple
    b: tuple

    def state(self, t, upper=False):
        val = abs if upper else float
        return tuple(val(u)+val(a)*exp(-self.rate[0]*t)+val(b)*exp(-self.rate[1]*t)
                     for u,a,b in zip(self.end,self.a,self.b,strict=True))

    def bound(self, floor):
        if max(map(abs,self.end)) >= floor:
            return None
        lo,hi=0.,1.
        while max(self.state(hi,True))>floor:
            hi*=2
        for _ in range(54):
            mid=(hi+lo)/2
            if max(self.state(mid,True))>floor:
                lo=mid
            else:
                hi=mid
        return hi


def solve(C, start, g, link, sensor, B):
    """sensor gives the conductance of powered pickups on each rail. None means the link is open."""
    assert all(isfinite(q) and q>0 for q in C)
    assert g>0 and all(q>=0 for q in sensor)
    k=0. if link is None else 1/link
    h=sensor[1]
    g+=sensor[0]
    j=tuple(x*B for x in sensor)
    u=final(g,h,k,j)
    l,r=rates(C,g,h,k)
    d=((j[0] - g*start[0] - k*(start[0]-start[1]))/C[0],
       (j[1] - h*start[1] + k*(start[0]-start[1]))/C[1])
    a=tuple((v+r*(x-y))/(r-l) for v,x,y in zip(d,start,u,strict=True))
    b=tuple(x-y-z for x,y,z in zip(start,u,a,strict=True))
    m=Modes(u,(l,r),a,b)
    assert max(abs(x-y) for x,y in zip(m.state(0.),start,strict=True))<1e-9
    return m


def passive_heat(C, start, g, link):
    """No pickup current, isolated source. Integrate signed link currents and square-law heat."""
    m=solve(C,start,g,link,(0.,0.),0.)
    a,b=m.a[0]-m.a[1],m.b[0]-m.b[1]
    l,r=m.rate
    def integral(x,y):
        return x*x/(2*l)+2*x*y/(l+r)+y*y/(2*r)
    joules=integral(a,b)/link
    feed=integral(m.a[0],m.b[0])*g
    stored=sum(c*v*v/2 for c,v in zip(C,start,strict=True))
    assert isclose(joules+feed,stored,rel_tol=1e-9,abs_tol=1e-10)
    t=[0.]
    if a*b<0:
        t.append(max(0.,log(-r*b/(l*a))/(r-l)))
    def diff(t):
        return a*exp(-l*t)+b*exp(-r*t)
    at=max(t,key=lambda x:abs(diff(x)))
    return dict(start_V=list(start),signed_drop_peak_V=diff(at),at_s=at,
                peak_W=diff(at)**2/link,link_J=joules,preamp_arms_J=feed,initial_J=stored)


def enclosure(g_min, link_max, s, B, floor, start=300.):
    """Worst positive voltage. Ignore pickup sinking. Cover zero to two powered pickups."""
    if not g_min or link_max is None:
        return dict(connected=False,guarantee=False)
    k=1/link_max
    C=(120e-6,60e-6)
    l,_=rates(C,g_min,0.,k)
    J=s*B
    result=dict(connected=True,link_max_ohm=link_max,return_upper_ohm=1/g_min,
                time_constant_max_s=1/l)
    for name,u in [('constant', final(g_min,0.,k,(J,J))),
                   ('positive_only',final(g_min+s,s,k,(J,J)))]:
        # For each actual network, w=u+exp(-C^-1 Gt)·(start,start) exceeds u.
        # No current is needed from the pickups to discharge either rail.
        amplitude=start*sqrt(sum(C)/40e-6)
        t=log(amplitude/(floor-max(u)))/l if max(u)<floor else None
        result[name]=dict(upper_final_V=u,modal_bound_s=t,margin_V=floor-max(u))
    return result


def short(C, start):
    """Ideal link short. Charge conservation does not determine a finite current peak."""
    v=sum(c*x for c,x in zip(C,start,strict=True))/sum(C)
    return dict(start_V=start,shared_V=v,equalization_J=(start[0]-start[1])**2/(2*sum(1/c for c in C)),
                peak_A=None)
