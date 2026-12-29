"""Trip, load and switch envelopes. The three U2 pin loads are independent. SI units."""
from math import exp,log
from itertools import product

V=15.75
MIN=14.25
S=V/50e-6
VERR=.006
OVER=.010
COMP=2e-6
GATE=5.50e-6
CG=18e-12
KICK=75e-12
CS=20e-12
CW=150e-12
CX=5e-12
CP=(2e-9,2.50e-9)
INPUT=50e-6
STRAY=5e-6
SHUNT=1500.
LIMIT=.001
POS=102000.
GND=34800.
GATE_RETURN=178000.
RREF=33000.
NAMES={'mode':(0.,143200.),'sdz':(22000.,178000.),'mute':(10000.,143200.)}


def pair(r):
    return (.99*r,1.01*r)if r else (0.,)


def par(r,p):return r*p/(r+p)


def extrema(rows):
    return {k:(min if k.startswith('min_')else max)(r[k]for r in rows)for k in rows[0]}


def ref():
    lo=2.475*.99e4/(.99e4+1.01e5)-.0001
    hi=2.525*1.01e4/(1.01e4+.99e5)+.0001
    return dict(min_V=lo,high_V=hi,low_trip_V=lo-VERR-OVER,high_trip_V=hi+VERR+OVER,
        sustain_V=2.525+1.01*RREF*(65e-6+2.525/(.99*110000.)))


def detector(name):
    # Allow arbitrary passive contacts during loss. Charge couples to PVCC or ground.
    a0,b0=NAMES[name]
    reference=ref()
    rows=[]
    for a,b,p in product(pair(a0),pair(b0),pair(3300.)):
        ra=a if name=='mute' else 0.
        frac=p/(ra+b+p)
        gam=(b+p)/(ra+b+p)
        x=a*p/(a+b+p)
        z=par(a+b,p)
        wire=CW if a else 0.
        # Upper moving comparison. The most adverse allocation is to ground on the fall.
        lag=S*(wire*gam*x+CS*frac*z)
        lower=-S*(wire*x+CX*z)
        trip=(reference['low_trip_V']-lag)/frac
        if name=='mode':
            high=MIN*p/(b+p)
            low=0.
        if name=='sdz':
            high=MIN*a/(33.+a)*p/(par(a,33.)+b+p)
            low=V*a/(1e6+a)*p/(par(a,1e6)+b+p)
        if name=='mute':
            high=MIN*1e6/(a+1e6)*p/(par(a,1e6)+b+p)
            low=V*33./(a+33.)*p/(par(a,33.)+b+p)
        rows.append(dict(min_high_V=high,low_V=low,min_trip_V=trip,min_ready_us=trip/S*1e6,
            min_high_margin_mV=(high-reference['high_trip_V'])*1000,
            positive_lag_mV=lag*1000,min_input_V=lower,corner_ratio=frac))
    return extrema(rows)


def pin():
    rows=[]
    for b,p in product(pair(POS),pair(GND)):
        g=par(p,1e7)
        top=(V+(INPUT+STRAY)*b)*p/(b+p)
        high=(MIN-.25-(INPUT+STRAY)*b)*g/(b+g)
        rows.append(dict(min_high_V=high,high_V=top,low_V=par(p,SHUNT)*(INPUT+STRAY+.25/b),
            min_drive_uA=((MIN-.25-2)/b-2/g)*1e6,ground_at_limit_uA=.30/b*1e6,
            min_theory_feed_V=2+b*(INPUT+2/par(5100.*.99,1e7)),
            held_high_after_low_request_V=(.25+(INPUT+STRAY)*b)*p/(b+p)))
    return extrema(rows)


def gate(feed=POS,pull=GATE_RETURN):
    rows=[]
    for a,b in product(pair(feed),pair(pull)):
        k=b/(a+b)
        tg=CG*par(a,b)*log((V*k-.25*k)/(.35-.25*k))
        rows.append(dict(min_high_V=(MIN-.25)*k,high_V=V*k,low_V=.25*k,
            unassisted_us=tg*1e6,single_point_charge_pC=5.5e-12*V*k*1e12,
            gate_feed_uA=(V+.3)/a*1e6))
    return extrema(rows)


def decay(initial,dt,cap,current,shunt=SHUNT,limit=LIMIT):
    # Guaranteed-discharge trial: limited current above the knee, resistive below.
    # Disregard helpful feeder/shunt conductance and reverse pulse.
    knee=shunt*limit
    assert current<limit
    if initial>knee:
        t=(initial-knee)*cap/(limit-current)
        if t>=dt:return initial-dt*(limit-current)/cap
        dt-=t
        initial=knee
    base=current*shunt
    return base+(initial-base)*exp(-dt/(shunt*cap))


def time_to(initial,threshold,cap,current,shunt=SHUNT,limit=LIMIT):
    base=shunt*current
    knee=shunt*limit
    assert threshold>base and limit>current
    charge=max(0.,initial-max(threshold,knee))*cap/(limit-current)
    tail=0.
    if threshold<knee:tail=log((min(initial,knee)-base)/(threshold-base))
    return charge+cap*shunt*tail


def discharge(name,load=INPUT,shunt=SHUNT,limit=LIMIT,delay=GATE):
    trip=detector(name)['min_ready_us']*1e-6
    start=pin()['high_V']+KICK/CP[0]+CX*V/CP[0]+.20*max(pair(GND))/min(pair(POS))
    on=load+STRAY+CX*S
    out=on+.25/min(pair(POS))
    free=trip-COMP-delay
    assert free>0
    surge=KICK/CP[0]
    end=decay(start,free,CP[1],out,shunt,limit)+surge
    lost=shunt*on
    low=-lost-(on*delay+KICK)/CP[0]
    target=time_to(start,.30-surge,CP[1],out,shunt,limit)
    activation=free*S-start-surge
    return dict(start_V=start,available_us=free*1e6,required_us=target*1e6,
        timing_us=(free-target)*1e6,activation_headroom_V=activation,max_end_V=end,min_end_V=low,
        min_reserve_mV=min(.3-end,.3+low,.3+activation)*1e3,
        total_delay_budget_us=(trip-target)*1e6,slowest_gate_us=((.3-lost)*CP[0]-KICK)/on*1e6)


def fixed_feed():
    # A direct commanded sink through at least 100 kΩ is too weak at the low limit.
    rate=(2-.3)/.05
    return dict(required_V_ms=rate,ground_current_uA=.3e6/1e5,
        positive_rail_V=2+1e5*(50e-6+2/6000.),
        minimum_static_pull_high_ohm=2/((MIN-2)/1e5-50e-6),
        maximum_static_pull_low_ohm=.8/(50e-6-.8/1e5))
