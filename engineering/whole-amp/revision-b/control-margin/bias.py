"""DC and heat bounds for the independent T05 command networks. SI unless labeled."""
from itertools import product
from math import fsum,inf

V=15.75
FLOOR=14.25
PIN=100000.
SHUNT=33000.
HI=50e-6
WIRE=33.
OPEN=1e6
PROBE=10e6
OPTIONS={'B':(100000.,22000.,43200.),'economy':(22000.,5100.,33000.),
         'middle':(10000.,5100.,33000.),'equal':(5100.,5100.,33000.)}


def pair(r):
    return .99*r,1.01*r


def par(r,p):
    return r/(1+r/p)


def input_eq(name,a,b,p,s,probe):
    # Local rail times f, in series with r, drives the input shunt.
    if name=='sdz':
        f,r=a/(a+s),b+par(a,s)
    elif name=='mute':
        f,r=1/(1+a/s),b+par(a,s)
    else:
        assert name=='mode'
        f,r=1.,b
    return f,r,par(p,probe)


def dc(name,a0,p0):
    cases=[]
    for a,b,p in product(pair(a0),pair(PIN),pair(p0)):
        def eq(s,probe=PROBE):
            return input_eq(name,a,b,p,s,probe)
        f,r,g=eq(WIRE if name=='sdz' else OPEN)
        q=dict(high_V=(f*FLOOR-r*HI)*g/(r+g),
               sink_uA=1e6*((f*FLOOR-2)/r-2/g),
               require_V=(2+r*(HI+2/g))/f)
        if name!='mode':
            # The unloaded low and high-current source examples maximize with no probe.
            f,r,g=eq(OPEN if name=='sdz' else WIRE,inf)
            path=par(r,g)
            q.update(low_zero_V=path*f*V/r,source_uA=1e6*((.8-f*V)/r+.8/g),
                     low_forced_V=path*(f*V/r+HI))
            # Minimum open-contact resistance at the limiting level.
            # SDZ uses +5 uA sourced by the pin. MUTE uses 50 uA sink and the probe.
            if name=='sdz':
                current=.8/p-5e-6
                cmd=.8+b*current
                q['open_ohm']=(V-cmd)/(cmd/a+current)
            else:
                current=2/par(p,PROBE)+HI
                cmd=2+b*current
                q['open_ohm']=cmd/((FLOOR-cmd)/a-current)
        cases.append(q)
    return {k:(min if k in ('high_V','source_uA','sink_uA') else max)(c[k]for c in cases)
            for k in cases[0]}


def heat(values,v,f,sink):
    # Ideal closed contacts and zero low MUTE current. R9 is separated.
    r10,r13,_=values
    a,b,p=f*r10,f*r13,f*SHUNT
    r=f*PIN
    node=(v-sink*r)*p/(r+p)
    feed=(v-node)/r
    j4=v/a+feed
    j5=v/b
    watts={'R8':r*feed**2,'R9':0.,'R10':v*v/a,'R11':r*feed**2,'R12':node**2/p,
           'R13':v*v/b,'R14':0.,'R15':0.,'R16':node**2/p}
    current=j4+j5+feed
    chip=2*node*sink
    assert abs(fsum(watts.values())+chip-v*current)<1e-12
    return dict(J4_mA=j4*1e3,J5_mA=j5*1e3,mode_mA=feed*1e3,
        total_mA=current*1e3,total_mW=v*current*1e3,
        input_pins_mW=chip*1e3,R_mW={k:w*1e3 for k,w in watts.items()},
        with_fault_mW=1e3*v*(current+v/r),rail_only_bound_mW=1e3*v*v*(1/a+1/b+3/r))


def screen(values):
    a,s,p=values
    return dict(R10_R13_R15_ohm=values,sdz=dc('sdz',a,SHUNT),
                mute=dc('mute',s,p),mode=dc('mode',0.,SHUNT),
                nominal=heat(values,15.,1.,0.),high=heat(values,V,.99,HI))
