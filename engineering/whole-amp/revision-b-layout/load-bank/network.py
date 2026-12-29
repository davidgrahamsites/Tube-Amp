"""Bound element stress for equal parallel strings and two single faults."""
from math import isclose,sqrt

MODES=('intact','open','short')


def pattern(series,parallel,state):
    if series<4 or parallel<3 or state not in MODES:
        raise ValueError('Use at least three strings of four parts each and a known fault state.')
    counts=[series]*parallel
    if state=='short':counts[0]-=1
    if state=='open':counts.pop()
    return counts


def peak(counts,n,low,high,power,voltage):
    # Maximize a chosen part's resistance and minimize its series companions.
    # At constant total power, minimize the conductance of the remaining strings.
    rem=counts.copy()
    rem.remove(n)
    s=high+(n-1)*low
    other=sum(1/(c*high)for c in rem)
    assert (n-1)*low>high
    r=s/(1+s*other)
    a=sqrt(power*r)/s
    b=voltage/s
    return dict(parts_in_hot_string=n,hot_string_ohm=s,other_S=other,
                load_at_peak_ohm=r,held_W_part_W=a*a*high,held_V_part_W=b*b*high,
                held_W_part_V=a*high,held_V_part_V=b*high)


def stress(series,parallel,nominal,tolerance,drift,state,power):
    counts=pattern(series,parallel,state)
    lo=nominal*(1-tolerance)*(1-drift)
    hi=nominal*(1+tolerance)*(1+drift)
    assert 0<lo<hi and power>0
    load=series*nominal/parallel
    rms=sqrt(power*load)
    factor=1/sum(1/n for n in counts)
    cases=[peak(counts,n,lo,hi,power,rms)for n in sorted(set(counts))]
    best=max(cases,key=lambda r:r['held_W_part_W'])
    assert best['held_V_part_W']==max(r['held_V_part_W']for r in cases)
    rmin,rmax=lo*factor,hi*factor
    assert rmin<=best['load_at_peak_ohm']<=rmax
    assert isclose(best['held_W_part_W']*rms**2,
                   power*best['load_at_peak_ohm']*best['held_V_part_W'])
    return dict(state=state,series=series,parallel=parallel,active_parts=sum(counts),
        count=series*parallel,per_part_min_ohm=lo,per_part_max_ohm=hi,drift_fraction=drift,
        nominal_ohm=nominal*factor,min_ohm=rmin,max_ohm=rmax,held_W=power,
        held_W_current_max_A=sqrt(power/rmin),held_W_voltage_max_V=sqrt(power*rmax),
        held_V=rms,held_V_total_min_W=rms**2/rmax,held_V_total_max_W=rms**2/rmin,
        held_V_current_max_A=rms/rmin,**best)


def compare(nominal,tolerance,watts):
    return [stress(n,m,nominal,tolerance,drift,fault,P)
            for P in watts for n,m in ((4,6),(6,9),(8,12))
            for fault in MODES for drift in (0.,.035)]
