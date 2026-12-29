"""DC, command release and transient current checks for a low-voltage stop request."""
from itertools import product
from math import inf,log,sqrt

RAIL=15.75
MIN=13.10
WIRE=33.
OPEN=1e6
PROBE=10e6
UP=315000.
CW=150e-12
KNEE=.24
TAG=('mode','sdz','mute')
# R10, R13, R15, R8/R11/R14, R12/R16 followed by the assumed adverse leakage per pin.
F=(100e3,22e3,43.2e3,100e3,33e3,0.)
RECOVERY=(10e3,10e3,43.2e3,102e3,34.8e3,8e-6)
TRIAL=(5100.,6800.,50000.,102000.,43200.,8e-6)
LIGHT=(22000.,10000.,50000.,102000.,43200.,0.)


def spread(x):
    return (.99*x,1.01*x) if x else (0.,)


def corners(pin,values):
    sd,mu,sh,b,p,_=values
    pull={'mode':0.,'mute':mu,'sdz':sd}[pin]
    return product(spread(pull),spread(b),spread(sh if pin=='mute' else p))


def source(pin,a,b,contact):
    if pin=='mode':return 1.,b
    if contact==0.:return (1. if pin=='sdz' else 0.),b
    f=1/(1+contact/a) if pin=='sdz' else 1/(1+a/contact)
    return f,b+1/(1/a+1/contact) if contact else b


def point(pin,a,b,p,volts,contact,probe,sink):
    f,r=source(pin,a,b,contact)
    g=1/p+1/probe
    v=(f*volts-r*sink)/(1+r*g)
    i=sink+v*g
    u=v+b*i
    if pin=='mode':supply=i
    elif pin=='sdz':supply=i+u/a
    else:supply=(volts-u)/a
    return dict(pin=v,command=u,feed=i,supply=supply)


def static(pin,values,rail):
    rows=[]
    leak=values[-1]
    for a,b,p in corners(pin,values):
        f,r=source(pin,a,b,WIRE if pin=='sdz' else OPEN)
        g=1/p+1/PROBE
        h=50e-6+leak
        d=dict(min_high_V=(f*rail-h*r)/(1+r*g),need_V=(2+r*(h+2*g))/f,
            min_reverse_budget_uA=((f*rail-2)/r-2*g-50e-6)*1e6)
        if pin!='mode':
            k,t=source(pin,a,b,OPEN if pin=='sdz' else WIRE)
            lo=5e-6+leak
            d.update(max_low_V=(k*RAIL+lo*t)/(1+t/p),forced_low_V=(k*RAIL+h*t)/(1+t/p),
                     min_low_budget_uA=1e6*((.8-k*RAIL)/t+.8/p-lo))
            if pin=='mute':
                i=h+2*g
                u=2+b*i
                margin=(rail-u)/a-i
                d.update(min_open_conductance_room_uS=1e6*margin/u)
            else:
                i=.8/p-lo
                u=.8+b*i
                d.update(min_open_conductance_room_uS=1e6*(u/a+i)/(RAIL-u))
        rows.append(d)
    return {k:(min if k.startswith('min_')else max)(r[k]for r in rows) for k in rows[0]}


def clamp(pin,values,pf=150.,rate=UP,charge_pF=25.,near_uA=5.):
    # Bound the two faces of the time-varying interval. The opposite diode only helps here.
    wire=0. if pin=='mode' else CW
    rows=[]
    for a,b,p in corners(pin,values):
        w=a*(KNEE+b*rate*wire)/(a+b)
        residual=(w-KNEE)/b-KNEE/p+near_uA*1e-6
        rows.append(dict(wire_excess_V=w,high_uA=max(0.,1e6*residual+rate*(pf+charge_pF)*1e-6),
            low_uA=max(0.,1e6*residual+rate*(5+charge_pF)*1e-6)))
    return {k:max(r[k]for r in rows) for k in rows[0]}


def low_face(pin,values,rate=UP,u=None,d=25.,leak=8e-6):
    # Open J4 and closed J5. Assume the command and pin start below the claimed faces.
    assert pin in ('sdz','mute')
    u=u if u is not None else (.35 if pin=='sdz' else .08)
    rows=[]
    for a,b,p in corners(pin,values):
        drive=u/a-(RAIL-u)/OPEN if pin=='sdz' else u/WIRE-(RAIL-u)/a
        cmd=drive+(u-.8)/b-rate*CW
        i=.8/p+(.8-u)/b-5e-6-leak
        margin=i-rate*(5+d)*1e-12
        rows.append(dict(cmd_uA=cmd*1e6,pin_uA=margin*1e6,
             max_junction_pF=i/rate*1e12-5,rate_V_ms=min(i/((5+d)*1e-12),(cmd+rate*CW)/CW)*.001))
    return dict(command_V=u,**{k:min(row[k]for row in rows)for k in rows[0]})


def release(pin,values,pf=150.,volts=MIN):
    """Conservative absolute sum of the two decaying modes after a wire opens at steady VP."""
    sd=pin=='sdz'
    cp=(pf+50)*1e-12
    vs=RAIL if sd else volts
    current=-(5e-6+values[-1]) if sd else 50e-6+values[-1]
    goal=.8 if sd else 2.
    rows=[]
    for a,b,p in corners(pin,values):
        probe=inf if sd else PROBE
        end=point(pin,a,b,p,vs,OPEN,probe,current)
        w=a*(KNEE+b*UP*CW)/(a+b)
        u0=vs+w if sd else -w
        v0=vs+KNEE if sd else -KNEE
        # KCL gives a 2x2 state matrix. Its positive decay rates are roots of a quadratic.
        q=(1/a+1/b+1/OPEN)/CW
        t=(1/p+1/probe+1/b)/cp
        disc=sqrt((q-t)**2+4/(b*b*cp*CW))
        slow,fast=(q+t-disc)/2,(q+t+disc)/2
        slope=((u0-v0)/b-v0*(1/p+1/probe)-current)/cp
        delta=v0-end['pin']
        assert (goal-end['pin'])*delta>0
        A=(slope+fast*delta)/(fast-slow)
        B=delta-A
        duration=log((abs(A)+abs(B))/abs(goal-end['pin']))/slow
        rows.append(dict(contact_u0=u0,pin_v0=v0,command_end=end['command'],pin_end=end['pin'],
             time_us=duration*1e6,slow_tau_us=1e6/slow,terms=[a,b,p,cp,probe if sd is False else None,current]))
    return max(rows,key=lambda r:r['time_us'])


def compare():
    options={'F':F,'recovery':RECOVERY,'light':LIGHT,'clamped':TRIAL,'leaky':TRIAL[:-1]+(12e-6,)}
    tables={name:{str(v):{k:static(k,case,v)for k in TAG}
            for v in (12.9,13.1,13.35,14.25,15.,15.75)} for name,case in options.items()}
    limits={str(pf):{k:clamp(k,TRIAL,pf)for k in TAG}for pf in (50,100,150)}
    lows={k:{'base':low_face(k,TRIAL),'more_cap':low_face(k,TRIAL,d=30.),
       'more_leak':low_face(k,TRIAL,leak=12e-6),'faster':low_face(k,TRIAL,rate=350000.)}
         for k in ('sdz','mute')}
    times={k:{str(pf):release(k,TRIAL,pf)for pf in (50,100,150)}for k in lows}
    big={k:clamp(k,TRIAL,150.,near_uA=50.)for k in TAG}
    return dict(values_ohm_and_leak_A=options,static=tables,limit_currents=limits,
        forced_50uA_clamp=big,low_faces=lows,release=times)
