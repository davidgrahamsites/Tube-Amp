"""Undervoltage, local reserve and switch timing. No simulated or physical switching."""
from itertools import product
from math import exp,log

D=(.99,1.01)
S=(.95,1.05)


def threshold(rtop):
    # Two separate TLV6700 INA+ channels. INB− goes to ground on each device.
    def ends(pair):
        values=[t*(1+rtop*a/(1e4*b))+rtop*a*i
                for a,b,t,i in product(D,D,pair,(-25e-9,25e-9))]
        return [min(values),max(values)]
    return dict(top_ohm=rtop,bottom_ohm=10000,fall_V=ends((.387,.400)),
                rise_V=ends((.396,.404)),overdrive_V=.010*(1+rtop*1.01/9900))


def main_rail(trip):
    # VP is the held local bridge rail. The diode and sense lead precede any credited hold time.
    # Include a separate 150 mV step for wiring, series drop and the current edge.
    start=trip['fall_V'][0]-trip['overdrive_V']-.15
    rows=[]
    for cap,load,delay in product((80,120,160,200),(.1,1.,2.,3.),(.30,.60,1.)):
        demand=load+.0005
        volts=start-demand*delay*1e3/cap
        rows.append(dict(cap_uF=cap,load_A=load,delay_ms=delay,rail_V=volts,
                         above_4V5=volts>=4.5,above_10V=volts>=10.))
    return dict(start_V=start,voltage_step_V=.15,reverse_allowance_A=.0005,
       response_allowance_us=100,open_us=200,front_open_us=500,
       no_isolation_50us_slope_V_ms=15.75/.05,
       max_load_for_10V_A=(start-10)*120e-6/.0003-.0005,
       max_load_for_4V5_A=(start-4.5)*120e-6/.0003-.0005,
       examples=rows)


def decay(reserve_uF,drain_mA,trip,resistance,cap_uF,leak_uA=2.,delay_ms=1.):
    # Use a worst-case independent ceiling on drain, even during partial conduction.
    # The shunt takes energy from C2. It does not draw the C2 discharge current from VA.
    start=trip['fall_V'][0]-trip['overdrive_V']-.05
    r=1/(1/resistance+1/22220.)
    tau=r*cap_uF*1e-6
    floor=leak_uA*1e-6*r
    held=(start-5.5)*reserve_uF*1e-3/drain_mA
    discharge=max(0.,held-delay_ms*.001)
    left=floor+(8.1-floor)*exp(-discharge/tau)
    need=tau*log((8.1-floor)/(.05-floor)) if floor<.05 else None
    return dict(reserve_uF=reserve_uF,drain_mA=drain_mA,shunt_ohm=resistance,C2_uF=cap_uF,
        start_V=start,tau_s=tau,floor_V=floor,time_to_5V5_s=held,drain_time_s=discharge,
        end_V=left,to_50mV_s=need,pass_50mV=left<.05)


def held_rail(trip):
    # Worst shunt uses the high resistance and a 10 ohm hot channel allowance.
    rows=[decay(c,i,trip,r,b)for c,i,r,b in product((240,300,400,500),(3.,5.),
                                                    (494.01,513.99),(37.6,56.4))]
    worst=max(rows,key=lambda r:r['end_V'])
    tests=[decay(c,i,trip,r,56.4)for c,i,r in ((180,5,513.99),(120,5,513.99),
           (240,8,513.99),(240,10,513.99),(240,5,1e12))]
    trigger=worst['start_V']
    # DC, healthy installation. The 5 x 100 uF bank is on the amplifier supply only.
    return dict(corners=len(rows),worst=worst,failures=tests,trigger_V=trigger,
        min_reserve_uF=5000*(worst['to_50mV_s']+.001)/(trigger-5.5),
        min_settled_V=14.25-1.25-.005*(2*503.99/3),
        charging_peak_A=15.75/(2*494.01/3),peak_series_part_W=15.75**2/(4*494.01),
        shunt_peak_A=8.1/494.01,shunt_peak_W=8.1**2/494.01,stored_C2_mJ=.5*.0564*8.1**2,
        shunt_gate_min_V_at_5V5=5.5-12e-6*33330,
        late_leak_ceiling_V=22220*2e-6,charged_bank_mJ=.5*.600*15.75**2)


def switches():
    # Two independent raw LED strings, each 2 LEDs, 4 x 499 ohms and a shared sink.
    # Assume 10 ohms hot for the drain switch. Shunt each LED with 100 kilohms.
    upper=15.75/(4*494.01)
    lower=(14.25-3.-10*(2*upper))/(4*503.99)-1.5/99000
    return dict(LED_low_mA=1e3*lower,LED_high_mA=1e3*upper,
      both_raw_mA=2e3*upper,raw_mW=2e3*upper*15.75,resistor_W=upper**2*503.99,
      low_gate_logic_budget_V=.25,good_gate_min_V_at_9V=9.-20.6e-6*101000,
      first_300us_drop_V=8.1*(1-exp(-.0003/((1/(1/494.01+1/21780))*37.6e-6))),
      local_stopped_extra_uA=1e6*(15.75/(343000*.99)+15.75/(86400*.99)+.0005),
      rejected_SS34_uA=20000,local_C21_C24_age_floor_uF=120,VA_bank_nominal_uF=500,
      VA_all_low_uF=300,VA_one_open_low_uF=240)


def result():
    vp=threshold(333000.)
    va=threshold(249800.)
    return dict(VP=vp,VA=va,bridge=main_rail(vp),amplifier=held_rail(va),switches=switches())


def budget(old):
    """Keep C21/C24 and the VA bank separate. Set out every provisional current term."""
    # R1 and U1 leave the bridge budget when the optical pole releases.
    prior=old['isolated_when_stopped']['residual']
    vp={k:v for k,v in prior['items'].items()if k not in ('U1_no_load_uA','R1_uA')}
    vp.update(VP_sense_uA=15.75e6/(343000*.99),PARK_uA=15.75e6/(86400*.99),
              D1_uA=500.,R1_off_uA=1.)
    # Sum simultaneous maxima even when two control states cannot coexist.
    va=dict(U1_no_load_uA=1500.,EQ_OUT_EQMID_uA=17.4e6/21780,VP_VA_monitors_uA=26.,
         VA_sense_uA=15.75e6/(259800*.99),gate_trip_uA=15.75e6/99000,gate_clamp_uA=15.75e6/32670,
         bulk_leak_uA=5*50.,D2_uA=50.,other_gate_uA=30.)
    # 3 mA is the earlier stopped study assumption only.
    return dict(VP_items=vp,VP_reserved_uA=sum(vp.values()),VP_to_3mA_uA=3000-sum(vp.values()),
                VA_items=va,VA_reserved_uA=sum(va.values()),VA_to_5mA_uA=5000-sum(va.values()),
                not_a_shared_limit=True)
