"""Check symmetric dc returns and the failure of an abrupt, powered input transition."""
from itertools import product
from math import pi,exp,log
import numpy as np

RS=499.
RMIN=494.01
RMAX=503.99
CF=1.5e-6
R=100e3
TOP=86400.
BOTTOM=21600.
VHI=15.75
DELTA=VHI/2


def solve(hz=0.,input_ohm=(48000.,72000.),bleeds=(R,R),rt=TOP,rb=BOTTOM,supply=15.,
          bias=(3.,3.),extra=(0.,0.),series=RS,film=CF,junction_pF=0.,cross=None):
    # Node order LINP, LINN, bias divider. The third row is the explicit source KCL.
    i=np.reciprocal(np.asarray(input_ohm,float))
    g=np.reciprocal(np.asarray(bleeds,float))
    p,n=g
    Y=np.array([[i[0]+p,0.,-p],[0.,i[1]+n,-n],[-p,-n,p+n+1/rt+1/rb]],complex)
    if cross:Y[:2,:2]+=np.array([[1.,-1.],[-1.,1.]])/cross
    if hz:
        w=2*pi*hz
        gsrc=1/(series+1/(1j*w*film))
        Y[:2,:2]+=np.eye(2)*(gsrc+1j*w*junction_pF*1e-12)
        return np.linalg.solve(Y,[gsrc,0.,0.])
    I=i*bias+extra
    return np.linalg.solve(Y,[I[0],I[1],supply/rt]).real


def gain(z,c,b=R,s=RS,ct=None,cj=0.,cross=None):
    def transfer(f,baseline):
        v=solve(f,(z,z),bleeds=(np.inf,np.inf)if baseline else(b,b),
                series=RS if baseline else s,film=c if baseline or ct is None else ct,
                junction_pF=0. if baseline else cj,cross=None if baseline else cross)
        return np.array([v[0]-v[1],v[1],v[2]])
    a=np.array([transfer(f,True)[0]for f in [20.,1e3,2e4]])
    d=np.array([transfer(f,False)for f in [20.,1e3,2e4]])
    y=d[:,0]/a
    return dict(Rin_ohm=z,C_reference_uF=c*1e6,ratio=abs(y).tolist(),
           trimmed_error_pct=(100*(abs(y)/abs(y[1])-1)).tolist(),
           phase_deg=np.angle(y,deg=True).tolist(),LINN_at_1k_mV=float(abs(d[1,1])*1000.))


def dc():
    def sample(s,t,u,v,w,p,n,leak):
        a,b,c=solve(input_ohm=(p,n),bleeds=(R*u,R*v),rt=TOP*t,rb=BOTTOM*w,
                    supply=s,extra=leak)
        return dict(rail_V=s,pin_V=[float(a),float(b)],diff_mV=float(1000*(a-b)),
             divider_V=float(c),supply_uA=float(1e6*(s-c)/(TOP*t)),
             inputs_ohm=[p,n],bleeds_ohm=[R*u,R*v],divider_ohm=[TOP*t,BOTTOM*w],
             leakage_uA=[1e6*e for e in leak])
    def worst(leak):
        return max((sample(*a,leak)for a in product((14.25,VHI),(.99,1.01),(.99,1.01),
                 (.99,1.01),(.99,1.01),(48e3,72e3),(48e3,72e3))),
                 key=lambda x:abs(x['diff_mV']))
    def unequal(voltage):
        x,y,tap=solve(supply=voltage)
        return dict(pins_V=[float(x),float(y)],diff_mV=1000*float(x-y),bus_V=float(tap))
    ground=solve(rt=TOP,rb=1e-6,supply=0.)
    weak=solve(input_ohm=(np.inf,np.inf),supply=15.75,extra=(-2e-6,0))
    return dict(ground_V=ground[:2].tolist(),ground_diff_mV=float(1000*(ground[0]-ground[1])),
        biased=[unequal(v)for v in (14.25,15.,VHI)],worst=worst((0,0)),
        plus_10nA=worst((-10e-9,0.)),plus_2uA=worst((-2e-6,0.)),
        open_input_2uA_V=weak.tolist(),rail_uA=VHI/(TOP+BOTTOM)*1e6,
        nominal_reduction=60000./(1+60000./R))


def mu():
    # Open inputs, external symmetric network. Longest pole is common mode.
    T=21780*.5*37.6e-6
    th=TOP*BOTTOM/(TOP+BOTTOM)
    bias_min=14.25*BOTTOM*.99/(TOP*1.01+BOTTOM*.99)
    bias_max=VHI*BOTTOM*1.01/(TOP*.99+BOTTOM*1.01)
    def peak(t,p):
        tp=log(t/p)*t*p/(t-p)
        return 8.1*p/(t-p)*(exp(-tp/t)-exp(-tp/p))
    cm=RMAX+R*1.01+2*th*1.01
    dm=RMAX+R*1.01
    tau=cm*1.65e-6
    up,dn=peak(T,tau),peak(2*T,tau)
    return dict(ref_V=[bias_min,bias_max],time_common_s=tau,time_differential_s=dm*1.65e-6,
          common_ohm=cm,up_V=up,down_V=dn,cell_V=[bias_min-dn,bias_max+up],
          ground_down_no_load_V=-peak(2*T,dm*1.65e-6)*R*1.01/dm)


def abrupt():
    def bound(ref,delta):
        step_limit=ref+.3
        factor=step_limit/delta
        return dict(reference_V=ref,delta_V=delta,max_return_ohm=RMIN*factor/(1.-factor),
                   max_transfer=factor,required_trim=1/factor)
    def ramp(t,ref=3.,delta=DELTA,z=100e3,c=1.65e-6):
        # Linear ramp, constant ideal bias. Ignore electrical clipping.
        tau=c*(RMIN+z)
        return ref-delta*z/(RMIN+z)*(-np.expm1(-t/tau))/(t/tau)
    g=bound(3.,DELTA)
    z=g['max_return_ohm']
    a,b=0.,1e5
    for _ in range(70):
        mid=(a+b)*.5
        if ramp(50e-6,z=mid)>-.3:a=mid
        else:b=mid
    x=1/(2*pi*20.*CF*(RMIN+z))
    return dict(ideal=g,low_bias=bound(2.5,8.1),unpowered=bound(0.,DELTA),
            ramp_50us_pin_V=float(ramp(50e-6)),ramp_50us_limit_ohm=a,
            ramp_50us_48k_V=float(ramp(50e-6,z=1/(1/R+1/48e3))),
            cross_ideal_V=3.-DELTA/2,
            max_trim_ratio=(1+46027.6/5760)/(1+46027.6/9301.509),
            effective_at20_over_plateau=1/(1+x*x)**.5,
            transfer_at1k=z/(RMIN+z)/(1+(x/50)**2)**.5,
            required_after_1k_20ratio=1/(1+x*x)**.5*(1+(x/50)**2)**.5,
            added_shunt_uF=(1/g['max_transfer']-1)*1.65,
            shunt_pole_Hz=1/(2*pi*RMIN*(1/g['max_transfer']-1)*1.65e-6))


def guard(load_uA=100.,c_uF=80.,wait_ms=5.,charge_V=5.7,precharged=True):
    # BAT54A common anode. Positive drop envelope uses a local reservoir, no battery.
    t=wait_ms*.001
    lower=14.25*990/(22220+990)-50e-6*1010 if precharged else 0.
    upper=VHI*1010/(21780+1010)+4e-6*1010
    available=upper/990+upper/21780+50e-6+load_uA*1e-6
    q=1.65*(charge_V+upper)
    qleak=available*t*1e6
    # 5 mV local series and wiring penalty imposed as a design condition.
    end=lower-(q+qleak)/c_uF-.005
    icap=(charge_V+upper)/RMIN
    pin=end-.5
    return dict(initial_V=[lower,upper],film_uC=q,other_uC=qleak,at_ms=wait_ms,
        cap_uF=c_uF,load_uA=load_uA,guard_floor_V=end,pin_floor_V=pin,margin_V=pin+.3,
        current_limit_required_mA=1000*icap,thermal_peak_mW=1000*icap**2*RMIN,
        max_extra_uA=1e6*((lower-.205)*c_uF*1e-6/t-q*1e-6/t-(available-load_uA*1e-6)),
        max_feed_uA=1.e6*VHI/21780,standing_uA=1.e6*VHI/23000.,
        feed_at_0p3V_uA=1.e6*((VHI-.3)/22000.-.3/1000.),
        timeconstant_ms=1e-3*c_uF*(21780*990)/(21780+990))


def evaluate():
    paths=[(48000.,1.455e-6),(60000.,CF),(72000.,1.545e-6)]
    return dict(dc=dc(),mute=mu(),abrupt=abrupt(),gain=[gain(*q) for q in paths],
          balanced_at_nominal=[gain(z,c,s=RS/1.6,ct=c*1.6)for z,c in paths],
          guard_cap_only=[gain(z,c,b=np.inf,cj=10.)for z,c in paths],
          guard_and_bleeds=[gain(*q,cj=10.)for q in paths],
          alternate=guard(),uncharged=guard(precharged=False),
          sink=guard(load_uA=3000.),small=guard(c_uF=40.),longer=guard(wait_ms=30.))
