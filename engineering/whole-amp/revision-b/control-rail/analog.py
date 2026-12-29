"""Analog risks from the midpoint and charged AC coupling. No pin clamp model."""
from itertools import product
import math
import numpy as np

V=15.75
K=1.380649e-23
MID=47e-6
VM=V/2


def mid(rate,top=22000.,bottom=22000.,cap=MID):
    k=bottom/(top+bottom)
    tau=k*top*cap
    def gap(t):
        rail=V-rate*t
        return k*(rail-rate*tau*math.expm1(-t/tau))-rail
    high=V/rate
    assert gap(0)<.5
    if gap(high)<=.5:return None
    low=0.
    for _ in range(66):
        p=.5*(low+high)
        if gap(p)>.5:high=p
        else:low=p
    return dict(rate_V_s=rate,at_ms=high*1000,rail_V=V-rate*high,
        tau_ms=1000*tau,ideal_C_tracking_mA=cap*rate*1000)


def noise(n=8192):
    # Ideal U1 followers. J1 AC-grounded via C1. Solve the three filter nodes at once.
    freq=np.linspace(20,20000,n+1)
    s=1j*2*np.pi*freq
    w=np.zeros((len(freq),3,3),complex)
    u=np.zeros((len(freq),3),complex)
    a,b,c=1/5100,1/5490,1/10000
    gf,gg=s*1200e-12,s*784e-12
    w[:,0,0]=1/(43200+1/(s*2.2e-6))+a+b
    w[:,0,1]=-b
    w[:,1,0]=-b
    w[:,1,1]=b+c+gf
    w[:,1,2]=-c-gf
    w[:,2,1]=-c
    w[:,2,2]=c+gg
    u[:,0]=a
    u[:,2]=gg
    y=np.linalg.solve(w,u[...,None])[...,0]
    assert np.max(abs((w@y[...,None])[...,0]-u))<1.e-14
    transfer=y[:,2]*s*.09/(1+s*.09)
    area=np.trapezoid(abs(transfer)**2,freq)
    density=math.sqrt(4*K*298.15*10000)
    return dict(density_nV_rtHz=density*1e9,white_unshaped_uV=density*math.sqrt(19980)*1e6,
        weighted_band_Hz=float(area),LINP_uV_rms=float(density*math.sqrt(area)*1e6),
        EQ_OUT_at_20_Hz=float(abs(y[0,2])),EQ_OUT_at_20_kHz=float(abs(y[-1,2])))


def resistor():
    m=9900.
    return dict(R_min_ohm=m,R_max_ohm=10100.,service_percent=1.,
        fault_step_V=16.25,fault_current_mA=16.25e3/m,fault_mW=16.25**2*1e3/m,
        rated_at_90C_mW=100*(155-90)/85,midpoint_mA=VM*1e3/m,midpoint_mW=VM**2*1e3/m,
        isolated_47uF_and_10k_only_s=10000*MID,bias_nV_at_10pA=1e9*10100*1.e-11,
        bias_mW_at_10pA=1e3*(1e-11)**2*10100,white_noise=noise(),
        bias_for_1mV_nA=1e6/10100,mid_energy_mJ=.5*1e3*MID*VM*VM)


def ramp(elapsed,duration,tau,bias=3.,source=VM):
    # LINP starts at 3 V. The internal bias moves to 'bias' at t=0.
    u=elapsed/tau
    return bias+(3.-bias)*math.exp(-u)+source*tau*math.expm1(-u)/duration


def duration(tau,bias):
    low,high=0.,10.
    for _ in range(64):
        t=(low+high)*.5
        if ramp(t,t,tau,bias)<-.3:low=t
        else:high=t
    return high


def start(tau,mid_tau):
    # No retained charge or audio. The internal node is fixed at 3 V.
    t=tau*mid_tau/(mid_tau-tau)*math.log(mid_tau/tau)
    value=3+VM*tau/(mid_tau-tau)*(math.exp(-t/mid_tau)-math.exp(-t/tau))
    return dict(peak_V=value,at_ms=t*1e3)


def analog():
    crossing=[mid(q)for q in (25.,625.,315000.)]
    corners=[mid(25.,a,b,c)for a,b,c in product((21780,22220),(21780,22220),(37.6e-6,56.4e-6))]
    times=(.0648,.09,.1188)
    fall=[]
    for bias in (3.,0.):
        for tau in times:
            fall.append(dict(tau_ms=1000*tau,post_bias_V=bias,at_50us_V=ramp(.00005,.00005,tau,bias),
                at_100ms_V=ramp(.1,.1,tau,bias),edge_ms=duration(tau,bias)*1000))
    return dict(R17=resistor(),C2_crossing=crossing,
        C2_at_25V_s_range_V=[fn(x['rail_V']for x in corners)for fn in (min,max)],
        C2_ideal_slope_at_10mA_V_s=.01/56.4e-6,C10_fall=fall,
        C10_nominal_rise=start(.09,.517),C10_slow_and_fast_mid=start(.1188,.517*.99*.8),
        high_Z_step_V=3-VM,discharged_restart_V=VM,retained_bias_fast_rise_V=3+VM,
        required_charge_uC=(VM-3.3)*1.5,required_50us_mA=(VM-3.3)*1.5*1000/50,
        C10_mJ=.5*1.5e-3*(VM-3)**2,C11_mJ=.5*1.5e-3*3**2,
        R3_interval_mA=16.25e3/(43200*.99),Cg_mA=.784*.315,Cf_mA=1.2*.315)
