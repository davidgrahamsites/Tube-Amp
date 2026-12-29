"""Three control inputs only. Preserve the local 50 µs rejection. SI unless labeled."""
from itertools import product
from math import log
from pathlib import Path
import sys

R=Path(__file__).resolve().parent.parent
sys.path[1:1]=[str(R/'control-margin'),str(R/'control-loss')]
import bias
import rail

V,FLOOR=15.75,14.25
RATE=700.
UP=315000.
C_MIN=145e-9
C_MAX=300e-9
C_X=5e-12
C_W=150e-12
I=50e-6
WIRE=33.
OPEN=1e6
PROBE=1e7
VALUES={'mode':(0.,16200.,3300.),'sdz':(100000.,16200.,3300.),'mute':(8200.,8200.,3300.)}


def corners(name):
    a,b,p=VALUES[name]
    return product(bias.pair(a) if a else (0.,),bias.pair(b),bias.pair(p))


def extrema(rows):
    return {key:(min if key.startswith('min_') else max)(r[key] for r in rows)
            for key in rows[0]}


def static(name):
    rows=[]
    for a,b,p in corners(name):
        f,r,g=bias.input_eq(name,a,b,p,WIRE if name=='sdz' else OPEN,PROBE)
        q=dict(min_high_V=(FLOOR*f-r*I)*g/(r+g),
               min_sink_uA=((FLOOR*f-2)/r-2/g)*1e6,
               need_supply_V=(2+r*(I+2/g))/f)
        if name!='mode':
            f,r,g=bias.input_eq(name,a,b,p,OPEN if name=='sdz' else WIRE,float('inf'))
            q.update(low_V=(V*f+r*I)*g/(r+g),min_source_uA=((.8-V*f)/r+.8/g)*1e6)
        rows.append(q)
    return extrema(rows)


def faces(name,speed=RATE,cap=C_MAX,leak=I):
    # Construct upper moving and lower fixed limits. Maxima use continuous intervals.
    a0,b0,p0=VALUES[name]
    amin,a=bias.pair(a0)
    bmin,b=bias.pair(b0)
    pmin,p=bias.pair(p0)
    ccmd=C_W if a else 0.
    gamma=(b+p)/(amin+b+p) if name=='mute' else 1.
    alpha=p/(bmin+p+(amin if name=='mute' else 0.))
    z=bias.par(a+b,p)
    x=a*p/(a+bmin+p)
    y=bias.par(a,b+p)
    base=leak*z
    top=base+speed*(x*gamma*ccmd+z*alpha*cap)
    bot=base+speed*(x*ccmd+z*C_X)
    utop=leak*x+speed*(y*gamma*ccmd+x*alpha*cap)
    ubot=leak*x+speed*(y*ccmd+x*C_X)
    # The rising rail shifts the pin boundary faster than its direct capacitive path.
    # gamma can be below 1 on MUTE. Add the extreme positive wire kick on that node.
    # For varying signs of rail speed, use the maximum disturbance on each node.
    if name=='mute':
        gamma_min=(bmin+pmin)/(a+bmin+pmin)
        wire_s=max((1-gamma_min)*UP,speed*gamma)
        top=base+x*wire_s*ccmd+speed*z*alpha*cap
        utop=leak*x+y*wire_s*ccmd+speed*x*alpha*cap
    command=gamma*V+utop
    pin=alpha*V+top
    # Every pin may see 5 pF to rail. No cap is added on a command.
    rise=((command+bot)/bmin+bot/pmin+bot/PROBE+leak+C_X*UP)/C_MIN
    fall=((pin+ubot)/bmin+pin/pmin+leak+C_X*speed)/C_MIN
    # The probe increases the negative derivative at positive pin voltage.
    fall+=pin/PROBE/C_MIN
    return dict(path_ohm=z,cross_ohm=x,ratio=alpha,cmd_ratio=gamma,upper_V=top,lower_V=-bot,
        cmd_add_V=utop,cmd_min_V=-ubot,max_cmd_V=command,max_pin_V=pin,
        rise_V_ms=rise/1000,fall_V_ms=fall/1000,min_cap_nF=max(rise,fall)*C_MIN*1e9/10000,
        start_open_V=(x*(V/OPEN+C_W*UP)+z*(leak+C_X*UP)) if name=='sdz' else None)


def hard_loss(name,cp):
    # Exact high pin from a 50 µs local supply drop. Constant worst pin current.
    rows=[]
    for a,b,p in corners(name):
        # J4 closed through zero ohms is one real counterexample.
        if name!='mute':a=0.
        end=rail.falling(a,b,p,cp,C_W if a else 0.,50e-6)[0]
        off=I*bias.par(a+b,p)
        rows.append(dict(end_zero_V=end,end_source_V=end+off,min_end_sink_V=end-off))
    return extrema(rows)


def power(v=V,mult=.99,current=I):
    # Both contacts held closed. Allow a high sink and zero MUTE current.
    _,bm,pm=VALUES['mode']
    ae=VALUES['sdz'][0]
    ap=VALUES['mute'][0]
    b,p=mult*bm,mult*pm
    node=(v-current*b)*p/(b+p)
    path=(v-node)/b
    branch=[b*path**2,0.,v*v/(mult*ae),b*path**2,node**2/p,
            v*v/(mult*ap),0.,0.,node**2/p]
    pins=2*node*current
    total_A=2*path+v/(mult*ae)+v/(mult*ap)
    assert abs(v*total_A-sum(branch)-pins)<1e-12
    return dict(rail_mA=1e3*total_A,rail_mW=1e3*v*total_A,pins_mW=1e3*pins,
                resistors_mW={f'R{i}':1e3*w for i,w in enumerate(branch,8)},
                with_fault_mW=1e3*v*(total_A+v/(mult*1e5)))


def release(name,cp=C_MAX):
    # Illustrative command-opening time, fixed rail and capacitance.
    assert name in ('sdz','mute')
    disable=name=='sdz'
    r=faces(name)
    u0=r['max_cmd_V'] if disable else r['cmd_min_V']
    v0=r['max_pin_V'] if disable else r['lower_V']
    limit=.8 if disable else 2.
    current=I if disable else -I
    supply=V if disable else FLOOR
    rows=[]
    for a,b,p in corners(name):
        f,t,g=bias.input_eq(name,a,b,p,OPEN,float('inf')if disable else PROBE)
        dc=(supply*f+t*current)*g/(g+t)
        x=bias.par(a,OPEN)
        total=x+b+g
        slow,fast=rail.poles((x*(b+g)*C_W+g*(b+x)*cp)/total,x*b*g*C_W*cp/total)
        derivative=((u0-v0)/b-v0/g+current)/cp
        first=(v0-dc+fast*derivative)/(1-fast/slow)
        second=v0-dc-first
        assert (dc-limit)*(v0-limit)<0
        crossing=slow*log((abs(first)+abs(second))/abs(limit-dc))
        rows.append(dict(limit_ms=crossing*1e3,slow_ms=slow*1e3))
    return extrema(rows)


def closed_start():
    u,v=.08,.20
    return dict(cmd_V=u,pin_V=v,cmd_inward_uA=min(
        u/WIRE-(V-u)/a+(u-v)/b-C_W*UP for a,b,p in corners('mute'))*1e6,
        pin_inward_uA=min(v/p+(v-u)/b-I-C_X*UP for a,b,p in corners('mute'))*1e6)


def minimum_input():
    # Necessary timing from the TI voltage and slew limits without the 100 kΩ path.
    return dict(min_slew_50us_V_ms=(2-.3)/.05,min_fall_us=(2-.3)*1e3/10.,
                slow_loss_ms=1000*V/RATE,hold_160uF_mA=160e-3*RATE,
                hold_200uF_mA=200e-3*RATE,hard_160uF_A=160e-6*UP,
                hard_200uF_A=200e-6*UP)


def make_case():
    return dict(static={k:static(k)for k in VALUES},faces={k:faces(k)for k in VALUES},
        nominal=power(15.,1.,0.),high=power(),loss={k:release(k)for k in ('sdz','mute')},
        J5_closed_start=closed_start(),drop_50us_220nF={k:hard_loss(k,220e-9)for k in VALUES},
        reject_all_bounds=dict(slow_1V_ms=faces('sdz',1000.)['upper_V'],
                               weak_cap_100nF_slew_V_ms=faces('mute')['fall_V_ms']*C_MIN/100e-9))


def small_cap_fault():
    # Counterexample with no command capacitance, open J5 forced shut and continuous sink.
    a,b,p=VALUES['mute']
    start=(V-(a+b)*I)*p/(a+b+p)
    current=I+start/b+start/p
    return dict(start_V=start,drop_V_ms=current/100e-9/1000)


def reference():
    controls={k:bias.dc(k,a,p) for k,a,p in
              [('mode',0.,33000.),('sdz',100000.,33000.),('mute',22000.,43200.)]}
    return dict(controls=controls,
        high_mW=bias.heat(bias.OPTIONS['B'],V,.99,I)['total_mW'])
