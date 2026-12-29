"""Conditional PARK model. Keep absolute device ratings distinct from imposed design limits."""
from math import sqrt,pi,log,exp
from itertools import product
import numpy as np

VP=15.75
R=4.7e6
RG=43200.
CF=1.5e-6
CP=470e-12
CO=2.5e-12
MAX_DRIFT=.05


def limits(leak_nA=12.5,charge_pC=60.,cap_pF=440.):
    # Bootstrap the enclosing interval with the TI absolute maximum range.
    # Assume no conductance driving outside 0..3.3 V except bounded leakage.
    lo,hi=R*(1-MAX_DRIFT),R*(1+MAX_DRIFT)
    rup,rdn=2*RG*.99,RG*.5*1.01
    rt=RG*.4*1.01
    pmin=-2*(7.5+.3)*rt/lo
    pmax=VP*rdn/(rup+rdn)+2*(13.5+6.3)*rt/lo
    b=min(0.,pmin)
    a=max(3.3,pmax)
    loss=leak_nA*1e-9*hi
    extra=charge_pC/cap_pF
    vmin,vmax=b-loss-extra,a+loss+extra
    return dict(assumed_leak_nA=leak_nA,assumed_charge_pC=charge_pC,cap_min_pF=cap_pF,
        park_V=[pmin,pmax],pin_V=[vmin,vmax],margin_V=min(vmin+.3,6.3-vmax),
        limit_charge_pC=(.3+b-loss)*cap_pF,limit_leak_nA=(.3+b-extra)/hi*1e9,
        pole_V=13.8,estimate_charge_pC=1.5*11+1.5*3+1*11,
        through_divider_uA=1e6*(VP-pmin)/rup)


def modes(co=CO):
    # AP, AN, LINP, LINN. Schur complement eliminates PARK divider.
    cap=np.diag([CF,CF,CP,CP])
    for i in [0,1]:
        u=np.eye(4)[i]-np.eye(4)[i+2]
        cap+=co*np.outer(u,u)
    g=1/R
    vp=1/(1/(.4*RG)+4*g)
    adm=np.eye(4)*g-g*g*vp*np.ones((4,4))
    return cap,adm,vp


def trajectory(direction,method):
    """Exact exponential solution at sample times. Floating U2 and no dc leakage."""
    cap,adm,rt=modes()
    rise=direction=='up'
    sign=1 if rise else -1
    delta=sign*VP/2
    v0=0. if rise else VP*.2
    v1=VP*.2 if rise or method=='J7' else 0.
    if method=='J7':v0=VP*.2
    z0=np.full(4,v0)
    z1=np.full(4,v1)
    u=np.array([CF*delta,0.,0.,0.])
    L=np.linalg.cholesky(cap)
    U=np.linalg.solve(L,np.eye(4))
    lam,V=np.linalg.eigh(U@adm@U.T)
    V=U.T@V
    assert min(lam)>0
    t=np.r_[0.,np.geomspace(1e-9,200.,360)]
    Y=np.linalg.solve(V,z0-z1)
    Q=np.linalg.solve(V,np.linalg.solve(cap,u))
    a=np.exp(-np.outer(t,lam))
    if method=='step':
        z=z1+((Y+Q)*a)@V.T
    else:
        rate=1./((11000. if rise else 22000.)*47e-6)
        b=(np.exp(-rate*t[:,None])-a)/(lam-rate)
        z=z1+(Y*a+rate*Q*b)@V.T
    assert max(abs(z[-1]-z1))<1e-7
    p=rt*(z.sum(axis=1)/R+v1/(.4*RG))
    ix=np.argmax(abs(z[:,2]-z[:,3]))
    return dict(method=method,direction=direction,AP_V=[float(min(z[:,0])),float(max(z[:,0]))],
        LINP_V=[float(min(z[:,2])),float(max(z[:,2]))],peak_difference_mV=1e3*float(z[ix,2]-z[ix,3]),
        peak_at_s=float(t[ix]),pole_V=float(np.max(abs(z[:,:2]-z[:,2:]))),
        park_V=[float(min(p)),float(max(p))],start_V=z[0].tolist())


def midpoint():
    # Regulated, existing R2 and C2. R1 independently disconnected. Quiet stiff J1.
    tau=22220*56.4e-6
    floor=1e-6*22220
    m0=8.1
    m6=floor+(m0-floor)*exp(-6/tau)
    m8=floor+(m0-floor)*exp(-8/tau)
    # HF blocker C1 through R3,R4 and a low, quiet source. Track divider node.
    slow=21780*37.6e-6
    a1=(43200*1.01+5100*1.01+100.)*2.42e-6
    k=(5100*1.01)/(43200*.99+5100*1.01)
    r=k*a1/(slow-a1)
    # A bound that combines maximum ratio with the slowest discharge.
    return dict(nominal_tau_s=22e3*47e-6,range_s=[slow,tau],bias_floor_V=floor,
        max_bias6_V=m6,max_bias8_V=m8,bias_target_s=tau*log((m0-floor)/(.05-floor)),
        C1_tau_s=a1,divider_multiplier=r,divider_error8_V=r*(m8-floor),
        up_peak_upper_V=k*a1*m0/(.5*slow-a1),
        switch_open_uA=VP/100e6*1e6,switch_drop_mV=1e3*VP/(2*21780+1),
        switch_closed_max_uA=1e6*VP/21780,feedthrough_pC=VP*150,
        C2_step_mV=1e3*150e-12*VP/37.6e-6,
        R17_mA=1000*16.25/9900,R17_mW=1000*16.25**2/9900,
        R17_8s_uA=1e6*m8/9900,unassisted_V=VP*.5)


def offset(pin_bias=3.):
    # Conditional matched internal bias, independent input resistors and exterior paths.
    best=0.
    for v,s1,s2 in product([14.25,VP],[-1,1],[-1,1]):
        for m1,m2 in product([-1,1],repeat=2):
            r1,r2=60e3*(1+.2*s1),60e3*(1+.2*s2)
            p1,p2=R*.5*(1+.05*m1),R*.5*(1+.05*m2)
            for sign in [-1,1]:
                ru,rd=2*RG*(1+sign*.01),.5*RG*(1-sign*.01)
                bus=(v/ru+pin_bias/(r1+p1)+pin_bias/(r2+p2))/(1/ru+1/rd+1/(r1+p1)+1/(r2+p2))
                d=(bus-pin_bias)*(r1/(r1+p1)-r2/(r2+p2))
                if abs(d)>best:
                    best=abs(d)
                    case=[v,bus,r1,r2,p1,p2,ru,rd]
    # Conservative series correction. At 3 V bias each added pole carries <1 uA DC.
    return dict(pin_bias_V=pin_bias,peak_mV=1000*best,condition=case,
        bridge_20dB_mV=1e4*best,film_20C_nA=VP*.5*1.5e-6/1250*1e9,
        two_film_72k_mV=2*VP*.5*1.5e-6/1250*72e3*1000)


def heat(unused_uA,r1_uA):
    imin=(14.25-2*1.5)/2021-1.5/99000
    imax=VP/1980
    idle=limits()['through_divider_uA']
    return dict(min_LED_mA=imin*1e3,max_branch_mA=imax*1e3,
        nominal_branch_mA=(15-2*1.25)/2,max_branch_mW=VP*imax*1000,
        max_1k_mW=VP**2/3960*1000,max_LED_mW=1.5*imax*1e3,
        max_100k_mW=1000*1.5**2/99000,rated_85C_mW=100*(155-85)/(155-70),
        switch_inrush_mA=.5/9.9*1000,pair_stored_uJ=.5*1.65e-6*.5**2*2e6,
        divider_active_uA=idle,added_max_mW=VP*(imax+idle*1e-6)*1e3,
        added_max_mA=1000*imax+idle/1000,
        parked_unassigned_uA=unused_uA+r1_uA-idle-1.-1.,
        parked_keep_R1_uA=unused_uA-idle-1.,
        delay_s=R*CF,slowest_nominal_s=R*1.05*1.65e-6,
        slowest_park_s=(R*1.05+4*RG*.4*1.01)*1.65e-6,
        open_contact_leak_uA=1e6*VP/100e6)


def noise():
    # White series terms plus four independent resistors injecting into a capacitive source.
    k=1.380649e-23
    T=358.15
    f,g=20,20000
    a=4*k*T
    z=22.6
    series=a*2*z*(g-f)
    p=a*4/(R*.95)*(z*z*(g-f)+(1/f-1/g)/(2*pi*1.35e-6)**2)
    return dict(series_nV=sqrt(series)*1e9,park_nV=sqrt(p)*1e9,subtotal_nV=sqrt(p+series)*1e9,
        added_source_tau_us=z*1.65,signal_uA=1e6*.9*sqrt((1/48000+2/(R*.95))**2+
        (2*pi*2e4*500e-12)**2))


def wire():
    return dict(awg=22,copper_mm=.76,jacket_mm=1.60,hot_grade_C=105,nominal_gap_mm=1.15-.76,
                hole_min_required_mm=1.05,wire_max_required_mm=.85,finished_min_guaranteed_mm=None,
                outer_gap_mm=4.6-1.6,ohm_20C=2*.1*59.4/1000,
                drop_100mA_mV=100*2*.1*59.4/1000,hot_drop_mV=100*2*.1*59.4/1000*1.2358)


def evaluate(unused,r1):
    return dict(park=limits(),more_charge=limits(charge_pC=120.),more_leak=limits(leak_nA=50.),
        step=[trajectory(d,m)for m in ['J7','step']for d in ['up','down']],
        retained_V=dict(fall=3.-VP*.5,rise=VP*.5,rise_biased=3.+VP*.5),
        heat=heat(unused,r1),noise=noise(),midpoint=midpoint(),wire=wire(),offset=offset())
