"""Standalone T05-A contacts. DC corner calculations use volts, amperes and ohms."""
from itertools import product
from rail import V, PIN, SHUNT, pair, parallel

LO=14.25
WIRE=(0.,33.)
HIGH=2.
LOW=.8
SINK=50e-6
PULL=pair(22000.)
BLEED=pair(43200.)


def high(factor,series,ground):
    # A source of factor times the local rail drives the pin through series.
    maximum=(LO*factor-HIGH)/series-HIGH/ground
    return dict(loaded_min_V=(LO*factor-series*SINK)*ground/(ground+series),
                unloaded_min_V=LO*factor*ground/(ground+series),
                unloaded_max_V=V*factor*ground/(ground+series),
                min_sink_limit_uA=maximum*1e6,
                min_external_load_ohm=HIGH/(maximum-SINK),
                required_rail_V=(HIGH+series*(HIGH/ground+SINK))/factor)


def low(source,series,ground):
    path=parallel(series,ground)
    return dict(no_bias_max_V=source*path/series,
                min_source_limit_uA=1e6*((LOW-source)/series+LOW/ground),
                source_50uA_max_V=(source/series+SINK)*path)


def envelope(cases):
    rows=list(cases)
    def extreme(k):
        select=min if '_min_' in k or k.endswith('limit_uA') else max
        return select(q[k] for q in rows)
    return dict(corners=len(rows),**{k:extreme(k)for k in rows[0]})


def logic():
    sd=tuple(product(PIN,PIN,SHUNT,WIRE))
    mu=tuple(product(PULL,PIN,BLEED))
    return dict(mode_high=envelope(high(1,r,p)for r,p in product(PIN,SHUNT)),
        sdz_high=envelope(high(a/(a+s),r+parallel(a,s),p)for a,r,p,s in sd),
        sdz_low=envelope(low(0,r+a,p)for a,r,p in product(PIN,PIN,SHUNT)),
        mute_high=envelope(high(1,a+r,p)for a,r,p in mu),
        mute_low=envelope(low(V*s/(a+s),r+parallel(a,s),p)for a,r,p in mu for s in WIRE))


def service(high_bias,rail=V,ratio=.99):
    # Both contacts ideal closed. No low-level pin current. FAULTZ held separately.
    a,b,p=100e3*ratio,22e3*ratio,33e3*ratio
    mode=(rail-high_bias*a)*p/(a+p)
    feed=(rail-mode)/a
    contact=rail/b
    j4=rail/a+feed
    current=contact+j4+feed
    watts=dict(R8=a*feed**2,R9=0.,R10=rail**2/a,R11=a*feed**2,
               R12=mode**2/p,R13=b*contact**2,R14=0.,R15=0.,R16=mode**2/p)
    pins=2*mode*high_bias
    assert abs(sum(watts.values())+pins-rail*current)<1e-12
    return dict(rail_V=rail,ohm_ratio=ratio,high_bias_uA=high_bias*1e6,
        J5_mA=contact*1e3,J4_mA=j4*1e3,rail_mA=current*1e3,rail_mW=current*rail*1e3,
        pin_mW=pins*1e3,worst_fault_extra_mA=rail/a*1e3,worst_fault_extra_mW=rail**2/a*1e3,
        plus_fault_mW=(current+rail/a)*rail*1e3,
        resistor_mW={k:w*1e3 for k,w in watts.items()})


def heat():
    # Same-contact comparison. Scope 0..50 uA sink when high, zero low input current.
    # Allow low R13 and high original R13. Worst added MODSEL current occurs at zero sink.
    added=V/min(PULL)-V/max(PIN)+V/(min(PIN)+min(SHUNT))
    open_bound=V/(min(PULL)+min(PIN)+min(BLEED))+V/(min(PIN)+min(SHUNT))
    assert open_bound<added
    # Independent of logic, for 0 <= node voltages <= rail, bound each rail branch.
    supply=V*(1/min(PULL)+4/min(PIN))
    return dict(closed_nominal=service(0.,15.,1.),closed_hot_no_bias=service(0.),
        closed_hot_50uA=service(SINK),added_closed_bound_mA=added*1e3,
        added_open_bound_mA=open_bound*1e3,added_closed_bound_mW=V*added*1e3,
        full_drop_mW={str(r):1e3*V*V/(.99*r) for r in [22000,33000,43200,100000]},
        pin_in_rails_limit_mA=1e3*supply,pin_in_rails_limit_mW=1e3*V*supply)
