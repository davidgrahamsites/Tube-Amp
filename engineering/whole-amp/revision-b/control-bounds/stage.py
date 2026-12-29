"""A separate controlled feed is a mathematical interface only. No physical sequence."""
from math import log
from limits import V,FLOOR,VALUES,C_MIN,C_MAX,C_W,C_X,UP,I,PROBE,OPEN,WIRE,bias,faces,corners

HOLD=.025
READY=.2
LOST=.95
# Positive feed ends of R8, J4 and R13 are the only connections to the hypothetical bus.


def qualify():
    p=1.01*3300.
    base=I*p
    charge=V*(C_W+C_X)
    final=READY+charge/C_MIN
    largest=max(faces(k)['max_cmd_V']for k in VALUES)
    time=max(C_MAX*p,C_W*101000.)
    delay=time*log((largest-max(base,HOLD))/(READY-max(base,HOLD)))
    assert base<READY and HOLD<READY and final<.3
    return dict(bus_max_V=HOLD,initial_max_V=largest,shunt_floor_V=base,
        ready_V=READY,slow_ms=1e3*time,whole_bus_decay_ms=1e3*delay,charge_nC=charge*1e9,
        cap_rise_mV=charge/C_MIN*1e3,final_V=final,unused_mV=(.3-final)*1e3,
        shunt_inward_uA=(READY/p-I)*1e6,
        ideal_160uF_loss_at_100mA_V=delay*.1/160e-6)


def edge(name):
    # Before the supply falls, X falls monotonically. Bound only the negative charge.
    # During the supply fall X is held near zero. The two-sided charge bound applies.
    q=qualify()
    final=q['final_V']
    earlier=faces(name)
    bmin=.99*VALUES[name][1]
    pmin=.99*VALUES[name][2]
    high=earlier['max_pin_V']
    up=earlier['max_cmd_V']
    feed=LOST if name!='mode' else HOLD
    shunt=1/pmin+1/PROBE
    adjunct=I+C_X*UP
    rise=((up+final)/bmin+final*shunt+adjunct)/C_MIN
    down=((high+feed)/bmin+high*shunt+adjunct)/C_MIN
    loss=((feed+final)/bmin+final*shunt+adjunct)/C_MIN
    high_state=min(((FLOOR-.15)*f-I*r)*g/(r+g)
        for a,b,p in corners(name)
        for f,r,g in [bias.input_eq(name,a,b,p,WIRE if name=='sdz'else OPEN,PROBE)])
    result=dict(pre_rise_V_ms=rise/1000,pre_fall_V_ms=down/1000,
                collapse_V_ms=loss/1000,high_with_150mV_drop_V=high_state)
    if name!='mode':
        result['wire_net_uA']=1e6*min((LOST-HOLD)/a+(LOST-final)/b-C_W*UP
                                        for a,b,p in corners(name))
    return result


def when_off():
    # Additional retained off-state condition for J4 from initially low, no positive step.
    u,v=1.10,.80
    return dict(wire_max_V=u,pin_max_V=v,
                wire_inward_uA=(u/101000.+(u-v)/16362.-(V-u)/OPEN)*1e6,
                pin_inward_uA=(v/3333.-(u-v)/16038.-I)*1e6)


def stage():
    return dict(bound=qualify(),slew={n:edge(n)for n in VALUES},sdz_hold=when_off())
