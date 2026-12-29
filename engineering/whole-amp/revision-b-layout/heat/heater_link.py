"""Resolve the warm 6.3 V equivalent and its switched ballast. All voltages and currents are RMS."""
from itertools import product
from math import isclose

NOMINAL=(4.2,4.2,42.,200.)
LOW,HIGH=5.67,6.93
RELEASE,INSERT=6.59,6.74
BYPASS=(.00184,.00368)
TOL=(.98,1.02)


def equivalent(parts):
    return 1./sum(1./r for r in parts if r is not None)


def branches(socket,parts):
    h1,h2,pilot,pair=tuple(0. if r is None else socket**2/r for r in parts)
    return dict(V5_W=h1,V6_W=h2,pilot_W=pilot,midpoint_each_W=.5*pair,load_W=h1+h2+pilot+pair)


def measure(source,rs,parts,harness,ballast,switch):
    """None opens the bypass. Zero models a short across the ballast."""
    load=equivalent(parts)
    r=ballast if switch is None else ballast*switch/(ballast+switch)
    current=source/(rs+harness+r+load)
    socket=load*current
    bypass_W=(current*r)**2/switch if switch else 0.
    resistor_W=(current*r)**2/ballast
    winding=source-current*rs
    volts=branches(socket,parts)
    p=current**2*harness
    total=volts['load_W']+bypass_W+resistor_W+p
    assert isclose(total,current*winding,rel_tol=1.e-12)
    assert isclose(source*current,total+current**2*rs,rel_tol=1.e-12)
    return dict(socket_V=socket,winding_V=winding,current_A=current,**volts,ballast_W=resistor_W,
                switch_pair_W=bypass_W,wire_W=p,secondary_out_W=total)


def modes(parts=NOMINAL):
    yield 'inserted',None
    yield 'bypass_low',BYPASS[0]
    yield 'bypass_high',BYPASS[1]
    yield 'short',0.


def enabled(state,sense):
    if state=='short':return False
    return sense>=RELEASE-1.e-12 if state=='inserted' else sense<=INSERT+1.e-12


def interval(source,rs,parts,wire,r,switch,gain):
    """Split a continuous source interval exactly at a detector crossing."""
    a,b=(v*source for v in TOL)
    k=measure(1.,rs,parts,wire,r,switch)['winding_V']*gain
    if switch is None:a=max(a,RELEASE/k)
    else:b=min(b,INSERT/k)
    return (a,b) if a<=b else ()


def loads(kind):
    if kind=='common':
        for t in (.9,1.1):yield tuple(x*t for x in NOMINAL)
    elif kind=='separate':
        for a,b in product((.9,1.1),repeat=2):
            yield (4.2*a,4.2*b,42.,200.)
    else:raise ValueError(kind)


def extremes(source,rs,kind):
    """Search specified component endpoints. Source thresholds are interior candidates."""
    summary={}
    runs=0
    transitions=0
    def put(family,state,x,parts,wire,r,switch,gain):
        nonlocal runs
        v=measure(x,rs,parts,wire,r,switch)
        if family=='allowed':assert enabled(state,v['winding_V']*gain)
        condition=dict(state=state,source_V=x,factor=x/source,wire_ohm=wire,ballast_ohm=r,
                       switch_ohm=switch,gain=gain,loads_ohm=parts,sense_V=v['winding_V']*gain)
        limits=summary.setdefault(family,{})
        for field,direction in [('socket_V',-1),*((n,1) for n in v)]:
            k=field+('_min' if direction<0 else '_max')
            if k not in limits or direction*(v[field]-limits[k]['value'])>0:
                limits[k]=dict(value=v[field],condition=condition)
        runs+=1
    for parts,w,r,gain in product(loads(kind),(0.,.02),(.22*.95,.22*1.05),(.99,1.01)):
        valid=[]
        for state,switch in modes():
            if state in ('inserted','short'):
                for scale in TOL:put('stuck_'+state,state,source*scale,parts,w,r,switch,gain)
            if state=='short':continue
            ends=interval(source,rs,parts,w,r,switch,gain)
            valid.append(ends)
            for x in ends:
                put('allowed',state,x,parts,w,r,switch,gain)
                if TOL[0]+1.e-10<x/source<TOL[1]-1.e-10:
                    transitions+=1
        # For each separately specified switch, the stable bands cover the whole source interval.
        for ends in valid[1:]:
            spans=sorted(x for x in [valid[0],ends] if x)
            assert spans and spans[0][0]==TOL[0]*source and spans[-1][1]==TOL[1]*source
            assert len(spans)==1 or spans[0][1]>=spans[1][0]
    vals=summary['allowed']
    return dict(cases=runs,source_intersections=transitions,limits=summary,
                within_screen=LOW<=vals['socket_V_min']['value']<=vals['socket_V_max']['value']<=HIGH)


def nominal(source,rs,parts=NOMINAL,wire=.02):
    out={}
    for name,switch in modes():
        row=measure(source,rs,parts,wire,.22,switch)
        out[name]=dict(**row,allowed=enabled(name,row['winding_V']))
    assert out['inserted']['allowed'] or out['bypass_high']['allowed']
    return out


def low_wire_limit(source,rs):
    # At 98% source with a common 90% load, this is the 5.67 V boundary of a warm bypass.
    parts=tuple(k*.9 for k in NOMINAL)
    r=.22*1.05
    sw=max(BYPASS)
    budget=equivalent(parts)*(source*TOL[0]/LOW-1.)-rs-r*sw/(r+sw)
    if budget<0:return None
    q=measure(source*TOL[0],rs,parts,budget,r,sw)
    if not enabled('bypass_high',q['winding_V']*1.01):return None
    assert abs(q['socket_V']-LOW)<1.e-11
    return budget
