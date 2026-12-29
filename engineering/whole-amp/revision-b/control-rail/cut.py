"""Conditional comparison for a settled, isolated opening. Units are SI inside calculations."""
import math
from inputs import R,read,prior
import dynamic
import bias

V=15.75
B=(100000.,22000.,43200.)
FLOOR=14.25
PIN=50e-12
F=5e-12/PIN
G=1/99000
WIRE=150e-12
EPS=.0001
CL=50e-9
CB=120e-6
SERIES=.064
I=.003
DRIFT=.05  # 50 µA/ms
INJECT=5e-6


def guard(load=I,local=CL,drift=DRIFT):
    assert load>=0 and local>0 and drift>=0
    # Bounds on Z=G^-1 in order command, pin. Include reciprocal wire coupling.
    zz=43632.
    beta_c=1+2+2*G*(zz+101000*F)
    beta_p=zz/(99000+zz)+2*F+2*G*zz*(1+F)
    gb=G+1/32670+1/bias.PROBE
    slide=load/CB
    step=SERIES*load
    edge=load/local+slide
    # Use the earlier common rail proof on the smooth reference, with arbitrary ±5 µA.
    slow=dynamic.stress(B,150.,5.,slide)
    z=max(v['path_ohm']for v in slow['controls'].values())
    terms=dict(smooth=beta_p*slide,direct=F*edge,
               resistive=(G*beta_c+gb*beta_p)*step/PIN,initial=(G+gb)*EPS/PIN,
               input=z*drift)
    speed=sum(terms.values())
    s=slow['controls']['sdz']
    sdz=s['max_above_V']+s['cross_ohm']*V/bias.OPEN+beta_p*step+EPS
    delta=slow['reserve_V']-(1+beta_p)*step-EPS
    return dict(load_mA=1000*load,local_nF=1e9*local,bias_change_uA_ms=drift*1e3,
        beta_cmd=beta_c,beta_pin=beta_p,z_pin_ohm=z,slow_V_ms=slide/1000,
        departure_mV=1000*step,rail_V_ms=load/local/1e3,pin_V_ms=speed/1e3,
        parts_V_ms={k:v/1e3 for k,v in terms.items()},absolute_margin_V=delta,sdz_max_V=sdz)


def residual():
    # Pricing a current budget. No clamp conduction or hidden extra bypass current assumed.
    item=dict(U1_no_load_uA=1500.,R1_uA=V/21780*1e6,R8_uA=(V+.30)*G*1e6,
              R9_uA=(V+.30)*G*1e6,J4_uA=(V+.3)/1e6*1e6,
              R13_uA=((V+.3)/120780.+V/1e6)*1e6,C21_C24_uA=100.)
    return dict(items=item,left_for_U2_outputs_and_other_uA=I*1e6-sum(item.values()))


def settle():
    # Decay of the maximum state error after the last contact change at a steady rail.
    d=read(R/'control-margin/results.json')['cases']['B']
    high=d['dc']['mute']['high_V']
    margin=FLOOR-d['dc']['mute']['require_V']
    low=max((bias.input_eq('sdz',a,b,p,bias.OPEN,math.inf)[0]*V/r+INJECT)*bias.par(r,p)
        for a in bias.pair(B[0]) for b in bias.pair(100000.) for p in bias.pair(33000.)
        for r in [bias.input_eq('sdz',a,b,p,bias.OPEN,math.inf)[1]])
    def t(tau,limit):return 1e6*tau*math.log((V+.6)/limit)
    mu=150e-12*43632.
    sd=150e-12*101000.
    return dict(MUTE_min_V=high,SDZ_max_V=low,margin_at_supply_floor_mV=1000*margin,
        MUTE_high_us=t(mu,high-2.),SDZ_low_us=t(sd,.8-low),
        both_to_0p1mV_us=t(sd,EPS),time_constant_us=sd*1e6,original=d['transient']['ramps'][:3],
        exceed_at_source_50uA_V={s:d['dc'][s]['low_forced_V'] for s in ('sdz','mute')})


def extra_edge(t):
    # Additional finite local excursion shared by the supply and the passive controls.
    v=.020*I
    s=guard()
    k=G*s['beta_cmd']+(G+1/32670+1/bias.PROBE)*s['beta_pin']
    return dict(test_ohm=.020,test_mV=1e3*v,rise_ns=t*1e9,
               slope_V_ms=s['pin_V_ms']+(k*v/PIN+F*v/t)/1e3,
               margin_V=s['absolute_margin_V']-(1+s['beta_pin'])*v)


def closed():
    result=guard()
    start=guard(0.)['pin_V_ms']
    limit=1000*I*(10-start)/(result['pin_V_ms']-start)
    return dict(residual=residual(),stop=settle(),nominal=result,
        current_for_slope_mA=limit,less_local=guard(local=25e-9),higher_current=guard(.005),
        doubled_bias_rate=guard(drift=.1),additional_edges=[extra_edge(t)for t in (10e-9,1e-9)])
