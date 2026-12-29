"""Standalone T05 control networks. Resistances in ohms. Voltages use U2 ground."""
from pathlib import Path
from math import inf,log,exp
from itertools import product
import sys

ROOT=Path(__file__).resolve().parent.parent
sys.path[1:1]=[str(ROOT/'control-loss'),str(ROOT/'control-margin')]
import bias
import rail

V,FLOOR=bias.V,bias.FLOOR
WIRE,OPEN,PROBE=bias.WIRE,bias.OPEN,bias.PROBE
NAMES=('mode','sdz','mute')
B=(*bias.OPTIONS['B'],1e5,33e3)
EQUAL=(*bias.OPTIONS['equal'],1e5,33e3)
MINIMAL=(1e4,1e4,43200.,1e5,33e3)
FEED=(1e4,1e4,43200.,102e3,33e3)
TRIAL=(1e4,1e4,43200.,102e3,34800.)
BASE={'B':B,'equal':EQUAL}
CANDIDATES={'minimal':MINIMAL,'higher_feed':FEED,'trial':TRIAL}
S=V/50e-6
CABLE=150e-12
CX=5e-12
D=25e-12
DROP=.24
I=5e-6
J=8e-6


def corners(name,case=TRIAL):
    sd,mu,shunt,feed,other=case
    a,p={'mode':(0.,other),'sdz':(sd,other),'mute':(mu,shunt)}[name]
    return product(bias.pair(a) if a else (0.,),bias.pair(feed),bias.pair(p))


def dc(name,case=TRIAL,leak=J):
    rows=[]
    for a,b,p in corners(name,case):
        f,r,g=bias.input_eq(name,a,b,p,WIRE if name=='sdz' else OPEN,PROBE)
        ih=bias.HI+leak
        e=2+r*(ih+2/g)
        row=dict(high_V=(f*FLOOR-ih*r)*g/(r+g),needed_V=e/f,
                 high_extra_uA=((f*FLOOR-2)/r-2/g-bias.HI)*1e6)
        if name!='mode':
            k,t,h=bias.input_eq(name,a,b,p,OPEN if name=='sdz' else WIRE,inf)
            il=I+leak
            row.update(low_V=(k*V+il*t)*h/(t+h),
                       low_extra_uA=((.8-k*V)/t+.8/h-I)*1e6,
                       forced_V=(k*V+ih*t)*h/(t+h))
            if name=='sdz':
                path=.8/p-il
                cmd=.8+b*path
                row.update(need_open_ohm=(V-cmd)/(path+cmd/a))
            else:
                path=ih+2/g
                cmd=2+b*path
                if (FLOOR-cmd)/a>path:row.update(need_open_ohm=cmd/((FLOOR-cmd)/a-path))
        rows.append(row)
    keys=set.intersection(*(set(w) for w in rows))
    return {key:(min if key in ('high_V','high_extra_uA','low_extra_uA') else max)
             (r[key] for r in rows)for key in sorted(keys)}


def heat(case=TRIAL,leak=J):
    # Both contacts closed. No low current. R9 remains 100 kΩ in each set.
    def point(v,k,sink):
        a,h=case[:2]
        b,z=k*case[3],k*case[4]
        pin=(v-b*sink)*z/(z+b)
        feed=(v-pin)/b
        j4=v/(k*a)+feed
        j5=v/(k*h)
        resist=[b*feed**2,0.,v*v/(k*a),b*feed**2,pin*pin/z,v*v/(k*h),0.,0.,pin*pin/z]
        watts={f'R{i}':w*1e3 for i,w in enumerate(resist,8)}
        load=(j4+j5+feed)*1e3
        chip=2*sink*pin*1e3
        assert abs(sum(watts.values())+chip-v*load)<1e-9
        return dict(total_mA=load,total_mW=v*load,input_pins_mW=chip,
                    J4_mA=1e3*j4,J5_mA=1e3*j5,mode_mA=1e3*feed,R_mW=watts)
    pair=3*V*leak*1000
    # All nodes between the rails. R13 includes the R14 branch.
    cap=1000*V*V*(1/case[0]+1/case[1]+2/case[3])/.99+pair
    fault=1000*V*V/(.99e5)
    high=point(V,.99,bias.HI)
    return dict(nominal=point(15.,1.,0.),high=high,three_pair_reverse_mW=pair,
                high_plus_reverse_mW=high['total_mW']+pair,broad_mW=cap,
                broad_with_fault_mW=cap+fault,low_fault_increment_mW=fault)


def raw(a,b,p,pf):
    return rail.falling(a,b,p,pf*1e-12,CABLE,50e-6)[0]+I*bias.par(a+b,p)


def optimized(a):
    # Best shunt given the high state constraint. Give the 0-ohm endpoint an ideal source.
    z=a*1.01
    r=101000+bias.par(z,OPEN)
    p=2/((FLOOR/(1+z/OPEN)-2)/r-bias.HI-2/PROBE)/.99
    q=(1.,a,p,1e5,33e3)
    return dict(pull_ohm=a,min_shunt_ohm=p,
           pin100_V=max(raw(*w,100) for w in corners('mute',q)),
           pin150_V=max(raw(*w,150) for w in corners('mute',q)),
           hot_mW=V*V*1000/(a*.99) if a else None)


def divider():
    lo,hi=0.,5100.
    for _ in range(40):
        m=(lo+hi)/2
        if optimized(m)['pin100_V']>.3:hi=m
        else:lo=m
    failed={key:{str(c):max(raw(*w,c)for w in corners('mute',case))for c in (100,150)}
            for key,case in [('B',B),('equal',EQUAL),('minimal_only',MINIMAL),('trial_only',TRIAL)]}
    return dict(cases=failed,scan=[optimized(a)for a in (0.,lo,2200.,5100.,10000.)],
            min_shunt_for_high_ohm=2/((FLOOR-2)/1e5-bias.HI),
            max_shunt_for_low_ohm=.8/(bias.HI-.8/1e5))


def barrier(name,pf,case=TRIAL):
    # Upper and lower faces use the same command allowance. Contacts can only help.
    cc=0 if name=='mode' else CABLE
    rows=[]
    for a,b,p in corners(name,case):
        w=(a*DROP+a*b*S*cc)/(a+b)
        f=(w-DROP)/b
        z=f-DROP/p+I
        rows.append(dict(wire_V=w,upper_uA=max(0.,z+S*(pf*1e-12+D))*1e6,
                         lower_uA=max(0.,z+S*(CX+D))*1e6))
    return {key:max(r[key]for r in rows)for key in rows[0]}


def floating(case=TRIAL,leak=J):
    # Inward face currents for two initially low networks, within the absolute barriers.
    def inward(name,u,v):
        cmd=[]
        pin=[]
        for a,b,p in corners(name,case):
            drive=(u/a-(V-u)/OPEN)if name=='sdz' else (u/WIRE-(V-u)/a)
            cmd.append(drive+(u-v)/b-S*CABLE)
            pin.append(v/p+(v-u)/b-I-leak-S*(CX+D))
        return dict(u_V=u,v_V=v,cmd_net_uA=min(cmd)*1e6,pin_net_uA=min(pin)*1e6)
    return dict(J4_open=inward('sdz',.66,.76),J5_closed=inward('mute',.06,.8))


def released(name,pf,case=TRIAL,leak=J):
    # Constant rail after command loss. Bound both exponentials for this fixed capacitance.
    on=name=='sdz'
    assert on or name=='mute'
    cp=pf*1e-12+2*D
    rows=[]
    for a,b,p in corners(name,case):
        f,r,g=bias.input_eq(name,a,b,p,OPEN,inf if on else PROBE)
        x=bias.par(a,OPEN)
        vs=V if on else FLOOR
        current=I+leak if on else -bias.HI-leak
        goal=.8 if on else 2.
        final=(f*vs+current*r)*g/(g+r)
        den=x+b+g
        slow,fast=rail.poles((x*(b+g)*CABLE+g*(x+b)*cp)/den,x*b*g*CABLE*cp/den)
        w=(a*DROP+a*b*S*CABLE)/(a+b)
        u0=vs+w if on else -w
        v0=vs+DROP if on else -DROP
        slope=((u0-v0)/b-v0/g+current)/cp
        first=(v0-final+fast*slope)/(1-fast/slow)
        last=v0-final-first
        assert (final-goal)*(v0-goal)<0
        t=slow*log((abs(first)+abs(last))/abs(goal-final))
        rows.append(dict(slow_us=slow*1e6,settled_by_us=t*1e6))
    return {key:max(r[key]for r in rows)for key in rows[0]}

def feedforward(pf,case=EQUAL):
    # Direct rail capacitor. Opposite command and wiring states set conflicting limits.
    t=V/S
    def faces(ff):
        rows=[]
        cf=ff*1e-12
        for a,b,p in corners('mute',case):
            cp=pf*1e-12+cf
            z=bias.par(a+b,p)
            den=a+b+p
            slow,fast=rail.poles((a*(b+p)*CABLE+p*(a+b)*cp)/den,a*b*p*CABLE*cp/den)
            amp=(1-fast/(cp*z))/(1-fast/slow)
            response=1-amp*exp(-t/slow)-(1-amp)*exp(-t/fast)
            # Positive limit with open J5, wire to ground and +5 µA.
            high=rail.falling(a,b,p,cp,CABLE,t)[0]+z*(I-response*S*cf)
            # Negative limit with hard closed J5, 5 pF within pin budget and −5 µA.
            path=bias.par(b,p)
            reverse=path*(I+S*(CX+cf)*(1-exp(-t/(cp*path))))
            rows.append((high,reverse))
        return max(q[0]for q in rows),max(q[1]for q in rows)
    def boundary(k):
        lo,hi=0.,100.
        assert (faces(lo)[k]>.30)!=(faces(hi)[k]>.30)
        for _ in range(38):
            m=(lo+hi)/2
            if (faces(m)[k]>.30)==(k==0):lo=m
            else:hi=m
        return (lo+hi)/2
    return dict(min_high_pF=boundary(0),max_low_pF=boundary(1),
                at_15pF_high_V=faces(15.)[0],at_15pF_low_V=-faces(15.)[1])
