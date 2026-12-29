"""Bound both transient limits without prescribing a contact time. Check legacy ramps."""
from itertools import product
from pathlib import Path
import sys

from bias import V, PIN, SHUNT, OPEN, pair, par
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'control-loss'))
import rail

LIMIT=.3
WIRE_PF=150.
DIRECT_PF=5.
RATE=315000.


def linear(values,us,pin_pf,wire_pf):
    a,r,p=values
    cp,cc,t=pin_pf*1e-12,wire_pf*1e-12,us*1e-6
    def max_release():
        return max(rail.release(*q,cp,cc,t)[0] for q in product(pair(a),pair(PIN),pair(SHUNT)))
    mode=max(rail.falling(0.,b,z,cp,0.,t)[0] for b,z in product(pair(PIN),pair(SHUNT)))
    mute=max(rail.falling(*q,cp,cc,t)[0] for q in product(pair(r),pair(PIN),pair(p)))
    return dict(fall_us=us,pin_pF=pin_pf,wire_pF=wire_pf,
                mute_V=mute,mode_V=mode,sdz_V=max_release(),
                open_J4_lower_V=rail.coupling(pair(a),pair(PIN),pair(SHUNT),cc,t)['negative_bound_V'])


def proof(name,pull,shunt,pin_pf,current_uA,rate=RATE,wire_pf=WIRE_PF,direct_pf=DIRECT_PF):
    # All extrema below are independent upper bounds over continuous resistance intervals.
    small_a,a=pair(pull)
    small_b,b=pair(PIN)
    _,p=pair(shunt)
    if name=='mode':wire_pf=0.
    cp,cc=pin_pf*1e-12,wire_pf*1e-12
    cx=direct_pf*1e-12
    z=par(a+b,p)
    x=a*p/(a+small_b+p)
    factor=p/(small_b+p+(small_a if name=='mute' else 0.))
    gamma=(b+p)/(b+p+small_a) if name=='mute' else 1.
    # Compare to slopes of the open MUTE divider or fully driven enable command.
    # For either node, bound |ratio*C_total - C_to_rail|, all splits and both slopes.
    assert gamma>=.5 and factor*cp>=cx
    cmd=par(a,b+p)
    cmd_above=rate*(cmd*gamma*cc+x*factor*cp)+x*current_uA*1e-6
    cmd_below=rate*(cmd*cc+x*cx)+x*current_uA*1e-6
    speed_upper=x*gamma*cc+z*factor*cp
    speed_lower=x*cc+z*cx
    leak=z*current_uA*1e-6
    upper=leak+rate*speed_upper
    lower=leak+rate*speed_lower
    worst=max(upper,lower)
    return dict(path_ohm=z,cross_ohm=x,ratio=factor,cmd_ratio=gamma,
        command_above_V=cmd_above,command_below_V=-cmd_below,
        max_above_V=upper,min_to_ground_V=-lower,reserve_V=LIMIT-worst,
        max_pin_leak_uA=1e6*(LIMIT-rate*max(speed_upper,speed_lower))/z,
        max_rate_V_ms=(LIMIT-leak)/max(speed_upper,speed_lower)/1e3,
        disabled_start_V=(lower+x*V/OPEN)if name=='sdz' else None)


def stress(values,pin_pf,current_uA,rate=RATE):
    a,b,p=values
    data={key:proof(key,x,y,pin_pf,current_uA,rate)
          for key,x,y in (('mode',0.,SHUNT),('mute',b,p),('sdz',a,SHUNT))}
    return dict(pin_pF=pin_pf,direct_within_pF=DIRECT_PF,command_pF=WIRE_PF,
        leakage_uA=current_uA,rate_V_ms=rate/1000,controls=data,
        reserve_V=min(q['reserve_V']for q in data.values()))


def run(values):
    rows=[linear(values,*q)for q in [(50,100,100),(100,100,150),(50,100,150),(50,50,150)]]
    states=[stress(values,cap,bias)for cap,bias in [(100,1),(50,3),(50,5),(100,5)]]
    states.append(stress(values,100,5,RATE/2))
    return dict(ramps=rows,slew=states)
