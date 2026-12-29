"""Paper check of two independent dry contacts on the same 15 V rail as the bridge."""
from itertools import product
from math import expm1, pi, log10

RAIL = (14.25, 15.75)
CONTACT = (0., 33.)    # Assumed closed path, including leads. No external voltage.
R100 = (99000., 101000.)
R33 = (32670., 33330.)
I_HIGH = .000050       # Test point at 2 V with 18 V supply. Elsewhere this is a sensitivity.
V_LOW, V_HIGH = .8, 2.


def par(a,b):
    return a*b/(a+b) if a+b else 0.


def control():
    cases = []
    for v,r,rs,rp,s in product(RAIL,R100,R33,R100,CONTACT):
        # Series resistance r. SD_CMD bleeds through rp. SDZ has its own shunt rs.
        source = v*rp/(s+rp)
        line = r+par(s,rp)
        low_path = par(rs, r+rp)
        closed = (source/line-I_HIGH)*par(line,rs)
        # MUTE command goes to ground when closed. Its upstream pull is rp to the rail.
        mute_short = v*s/(s+rp)
        cases.append(dict(sdz_closed_V=closed,sdz_max_sink_uA=1e6*((source-V_HIGH)/line-V_HIGH/rs),
             sdz_max_source_uA=1e6*V_LOW/low_path,sdz_open_50uA_V=I_HIGH*low_path,
             mute_open_V=v-I_HIGH*(r+rp),mute_closed_uA=1e6*(V_LOW-mute_short)/line,
             mute_closed_50uA_V=mute_short+I_HIGH*line,modsel_V=v-I_HIGH*r,
             low_no_shunt_uA=1e6*V_LOW/(r+rp)))
    keys = {'sdz_open_50uA_V','mute_closed_50uA_V'}
    values = {k:(max if k in keys else min)(p[k] for p in cases) for k in cases[0]}
    assert values['sdz_closed_V'] > 2 and values['mute_open_V'] > 2
    assert values['sdz_open_50uA_V'] > .8 and values['mute_closed_50uA_V'] > .8
    assert values['sdz_max_source_uA'] > values['low_no_shunt_uA']
    states = [dict(enable_closed=bool(en),play_closed=bool(play),sdz=int(en),mute=1-int(play),
                   both_enabled=bool(en and play)) for en,play in product((0,1),repeat=2)]
    return dict(assumptions=dict(rail_V=RAIL,contact_ohm=CONTACT,service_R100_ohm=R100,
                service_R33_ohm=R33,high_sink_uA=50,VIH_V=V_HIGH,VIL_V=V_LOW),
                corners=len(cases),targets=states,extremes=values)


def loss():
    # Linear fall from the high rail. The MUTE pin was held at that rail through two resistors.
    # Pin capacitance is an assumption, not a specified device parameter.
    rows = []
    for pf,ms in product((10,50,100),(0.1,1.,5.)):
        tau = 2*max(R100)*pf*1e-12
        t = ms*.001
        end = max(RAIL)*tau/t*(-expm1(-t/tau))
        rows.append(dict(pF=pf,fall_ms=ms,tau_us=1e6*tau,end_V=end,over_300mV=end>.3))
    return dict(open_mute=rows,above=sum(r['over_300mV'] for r in rows),
                assumed_zero_leakage=True)


def analog():
    # C is one coupling part. The gain table specifies the effective input resistance.
    nominal = 1.5e-6
    cases = []
    for name,dc in [('nominal',0.),('trial_initial',.05),('trial_after',.07),('TDK_unsorted',.10)]:
        delta = .2 if dc else 0.
        pair = []
        for sign in (1,-1):
            r = 60000*(1+sign*delta)
            c = nominal*(1+sign*dc)
            pole = 1/(2*pi*r*c)
            pair.append(dict(R_ohm=r,C_uF=c*1e6,pole_Hz=pole,
                             loss_20Hz_dB=10*log10(1+(pole/20)**2)))
        cases.append(dict(state=name,corners=pair))
    return dict(signal=cases,source_ohm_for_1ms_at_1p65uF=.001/1.65e-6,
                bridge_ratio=[10**(db/20) for db in (19,20,21)],
                rail_midpoint_at15_V=[15*(1+d)/2 for d in (-.001,.001)],
                midpoint_nominal_tau_s=par(22000,22000)*47e-6,
                midpoint_nominal_current_mA=15e3/44000,
                pair_current_max_mA=max(RAIL)/(.99*44000)*1000,
                equal_legs_resistor_mW=1000*(max(RAIL)/2)**2/(22000*.99),
                single_R100_bound_mW=1000*max(RAIL)**2/min(R100),
                single_R33_bound_mW=1000*max(RAIL)**2/min(R33),
                bulk_energy_mJ=1000*.5*(2*100e-6)*15**2)


def land():
    # TI drawing 4210213-2/E turned clockwise. Positive y goes down in this top view.
    pins = []
    for i in range(32):
        sign = -1 if i<16 else 1
        y = ((i if i<16 else 31-i)-7.5)*.65
        pins.append((i+1,3.70*sign,round(y,3)))
    vx,vy = (-1.95,-.65,.65,1.95),(-4.55,-3.25,-1.95,-.65,.65,1.95,3.25,4.55)
    in_opening = sum(abs(x)<4.11/2 and abs(y)<4.36/2 for x,y in product(vx,vy))
    assert in_opening == 16
    return dict(center_mm=pins,nominal_copper_gap_mm=3.70-1.80/2-5.20/2,
                lead_land_xy_mm=[1.8,.3],thermal_copper_xy_mm=[5.2,11],
                thermal_mask_xy_mm=[4.11,4.36],via_x_mm=vx,via_y_mm=vy,
                via_diameter_mm=.20,via_centers_inside_mask=in_opening,
                via_edge_margin_x_mm=4.11/2-max(vx)-.20/2,
                via_edge_margin_y_mm=4.36/2-1.95-.20/2)
