"""R1 contact and 499 Ω per input. Conditional charge accounting for intentional transfers."""
from math import log,pi,sqrt
from itertools import product
import numpy as np


def swing(t,drive,pole):
    if abs(drive-pole)<1.e-13:return t/drive*np.exp(-t/drive)
    return (np.exp(-t/drive)-np.exp(-t/pole))*pole/(drive-pole)


def response(drive,ix,cap,series,c1=2.2e-6,stiff=True):
    pole=(ix+series)*cap
    low=48.3e3*c1
    k=(5100./48300.) if stiff else 0.
    ratio=k*low/(drive-low)
    t=np.r_[0.,np.geomspace(1.e-6,20.,640)]
    h=(1+ratio)*swing(t,drive,pole)-ratio*swing(t,low,pole)
    m=8.1*(1-np.exp(-t/drive))
    eq=m-8.1*ratio*(np.exp(-t/drive)-np.exp(-t/low))
    voltage=8.1*h
    assert max(abs(np.diff(eq)))<.2 and min(np.diff(eq))>-1.e-12
    v=voltage*ix/(ix+series)
    j=int(v.argmax())
    return dict(T_s=drive,pole_s=pole,peak_diff_V=float(v[j]),peak_s=float(t[j]),
                peak_charge_uA=1.e6*float(voltage[j])/(ix+series),
                peak_resistor_mW=1000*(float(voltage[j])/(ix+series))**2*series,
                at_640ms_after_crest_V=float(np.interp(t[j]+.64,t,v)))


def upper(drive,ix=72000.,series=503.99,cap=1.65e-6):
    # Peak with unity transfer. A positive unit-mass lag at the source cannot increase it.
    pole=(ix+series)*cap
    t=log(drive/pole)*drive*pole/(drive-pole) if drive!=pole else pole
    v=float(swing(t,drive,pole))*8.1
    return dict(drive_s=drive,tau_s=pole,peak_s=t,peak_V=v,constant_3V_range=[3-v,3+v],
                min_at_bias_2p5_V=2.5-v,max_at_bias_3p5_V=3.5+v)


def supply(charge_nC=100.,current_uA=100.,motion_V=.1):
    # Voltage on upstream plate (A) integrates charge. Output pin follows divider + residual.
    extra=motion_V+charge_nC*1e-9/1.35e-6
    low=-.02-extra
    high=3.4+extra
    pick=503.99*current_uA*1.e-6
    pin_low=low-pick
    pin_high=high+pick
    drop=max(3.3-low,high)+pick
    return dict(charge_nC=charge_nC,current_uA=current_uA,motion_V=motion_V,
            A_V=[low,high],pin_V=[pin_low,pin_high],margin_V=min(pin_low+.3,6.3-pin_high),
            drop_V=drop,current_mA=1000*drop/494.01,power_each_mW=1000*drop*drop/494.01,
            charge_limit_nC=(.28-motion_V-pick)*1.35e3)


def resistance_for(peak):
    # Monotone comparison. An admissible contact transfer with 0.1 V residual reserve.
    low,high=1e-6,1e9
    for _ in range(70):
        trial=(low+high)*.5
        if upper(.409464,trial)['peak_V']<peak:low=trial
        else:high=trial
    return low


def stopped(reserve_uA,contact_removed_uA):
    # Both film currents are conservatively assigned to the supply.
    available=reserve_uA+contact_removed_uA-1.
    return dict(no_R1_unassigned_uA=available,after_250uA_each_uA=available-500.,
                cap_rate_limit_V_per_ms=250e-6/1.65e-6/1000,
                time_3p3V_ms=3.3*1.65e-6/250e-6*1000,
                qualify=False)


def evaluate():
    up=.5*21780*37.6e-6
    down=2*up
    subsets={}
    for name,tt in [('up',(up,.5*22220*56.4e-6)),('down',(down,22220*56.4e-6))]:
        rows=[response(t,ix,c,s,c1,stiff)for t,ix,c,s,c1,stiff in product(tt,[48e3,72e3],
           [1.35e-6,1.65e-6],[494.01,503.99],[1.98e-6,2.42e-6],[False,True])]
        a=upper(min(tt))
        assert a['peak_V']>max(row['peak_diff_V']for row in rows)
        subsets[name]=dict(screened=len(rows),bound=a,nominal=response(.517 if name=='up' else 1.034,60e3,1.5e-6,499.),
             largest=max(rows,key=lambda z:z['peak_diff_V']),
             current_uA=max(q['peak_charge_uA']for q in rows))
    t=1.65e-6*503.99
    def pulse(v):
        return dict(V=v,max_mA=1000*v/494.01,peak_mW=1000*v*v/494.01,
                    stored_uJ=.5*1.65*v*v)
    return dict(pulses=[pulse(v)for v in [3.6,supply()['drop_V'],7.875,8.1,9.0,11.1,15.75]],
        derating={str(air):dict(mW=250*min(1,(155-air)/70),V=sqrt(494.01*.25*min(1,(155-air)/70)))
                  for air in (70,85,90,100,105,115,125)},
        at_150k=upper(up,150e3),R_target_ohm=resistance_for(2.7),
        wrong_step_V=3.-7.875*48000/(48000.+503.99),
        wrong_step_uA=1e6*7.875/(48000.+503.99),
        rise_charge_uA=1e6*1.65e-6*8.1/up,
        sweeps=subsets,oversize_input=upper(up,1.e6),oversize_example=response(up,1.e6,1.65e-6,499.,stiff=False),high_Z_V=3.+8.1,
        parked=supply(),oversize_charge=supply(200.),late_swing=supply(motion_V=.25),
        slope_50us_mA=3./50e-6*1.65e-6*1e3,
        thermal_noise_nV=1e9*sqrt(8*1.380649e-23*358.15*503.99*(20000-20)),
        added_RC_ms=1e3*t,source_remaining_ohm=1e-3/1.65e-6-503.99,
        max_signal_uW=1e6*503.99*(.90/48000.)**2,
        closed_contact_mW=1000*(15.75/21780)**2,unexpected_mA=1000*7.875/494.01,
        underpowered_mA=1000*3.6/494.01,signal_drop_mV=1000*.9*503.99/48000.,
        release=False,holds=['MUTE bias and impedance','residual charge and slew',
            'U1 rail tracking and backfeed','abrupt loss','drive and heat rerun','unverified hardware'])
