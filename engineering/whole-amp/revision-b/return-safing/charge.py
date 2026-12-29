"""Charge barriers for the separated U2 nodes and the two U1 follower inputs."""
from math import exp,log
from itertools import product

R=(4.465e6,4.935e6)
D=(.99,1.01)


def park(nodes):
    # Solve for both polarities of passive PARK drift with all four signal legs.
    def node(v,a,b,rs):
        top,bottom=86400*a,21600*b
        return (v/top+sum(q/r for q,r in zip(nodes,rs)))/(1/top+1/bottom+sum(1/r for r in rs))
    values=[node(v,a,b,rs)for v,a,b in product((0.,15.75),D,D)for rs in product(R,repeat=4)]
    return min(values),max(values)


def parked(q_pc=60.,leak_nA=12.5,c_pf=440.):
    # A passive internal path is allowed toward any voltage from zero to 3.5 V or an open circuit.
    # These trial faces are accepted only when all resulting values remain inside the same faces.
    p=park((-9.8,-.3,-.3,-.3))[0],park((13.,4.9,4.9,4.9))[1]
    drop=R[1]*leak_nA*1e-9
    extra=q_pc/c_pf
    lo=min(p[0]-drop,0.)-extra
    hi=max(p[1]+drop,4.7)+extra
    # Film state x = AC_P - EQ_OUT. During an open interval x tends to PARK - EQ_OUT.
    # Include 60 nC of unexplained film charge and 12.5 nA per leg in either direction.
    e=(-.15,9.3)
    film=.060/1.35
    # Opening from play requires -8.5 <= x_P <= 3.4 V and 0 <= x_N <= 4.7 V.
    x=(min(-8.5,p[0]-e[1]-drop)-film,max(3.4,p[1]-e[0]+drop)+film)
    pos=(e[0]+x[0],e[1]+x[1])
    neg=(min(0,p[0]-drop)-film,max(4.7,p[1]+drop)+film)
    switch=max(hi-min(pos[0],neg[0]),max(pos[1],neg[1])-lo)
    enclosed=lo>=-.3 and hi<=4.9 and pos[0]>=-9.8 and pos[1]<=13 and neg[0]>=-.3 and neg[1]<=4.9
    return dict(pin_charge_pC=q_pc,leak_nA=leak_nA,minimum_pF=c_pf,PARK_V=p,
        leakage_V=drop,edge_V=extra,pin_V=[lo,hi],AC_P_V=pos,AC_N_V=neg,
        across_switch_V=switch,barriers_close=enclosed,screen=enclosed and switch<=15,
        idle_gate_charge_pC=(.30+p[0]-drop)*c_pf,zero_pin_injection_uA=p[1]/R[0]*1e6+leak_nA*.001)


def turn_on():
    # A hard zero on either LIN input is a rejected connecting state. This is a parked precharge only.
    # A common restoring source with four branches slows the collective settling mode.
    tau=(R[1]+4*17280*1.01)*1.65e-6
    mismatch=10.*exp(-60./tau)+12.5e-9*R[1]
    return dict(tau_upper_s=tau,from_10V_after_60s_V=mismatch,leak_floor_V=12.5e-9*R[1],
        requested_match_V=.050,connection_current_uA=.050/494.01*1e6,
        adverse_3V_connection_mA=3./494.01*1000,
        shunt_charge_step_V=60/440,conditional_first_pins_V=[2.5-.05-60/440,3.5+.05+60/440],
        common_bias_window_V=[2.5,3.5],motion_reserve_V=.05,
        play_pins_V=[2.5-1.-.05-60/440,3.5+1.+.05+60/440])


def followers(leak_uA=.25,external_uA=1.,extra_uA=0.):
    # Low-frequency zero-supply screen after the large charges and the two small filter groups settle.
    # Each pin is allowed a separate leakage source. A conducting output is outside this reduced model.
    pull=22220.
    i=leak_uA*1e-6
    # C10 charge discharges through the AC_P return with U1.1 still on the other plate.
    i10=(9.8+3.3)/R[0]+12.5e-9
    # Channel A. The resistor and ideal shared trace tie output 1 directly to input 2.
    a_out=(2*i+i10)*pull
    # Channel B. R3 is cut off. The switch and LP_IN can still deliver current through R4.
    total_input=(external_uA+extra_uA)*1e-6
    b_out=(3*i+total_input)*pull
    lp=b_out+(i+total_input)*5151+i*(5544.9+10100.)
    bias=2e-6*22220.+i*(22220.+10100.)
    return dict(per_pin_uA=leak_uA,front_leak_uA=external_uA,extra_U1_uA=extra_uA,
      C10_uA=i10*1e6,EQ_OUT_abs_V=a_out,EQMID_abs_V=b_out,LP_IN_abs_V=lp,BIAS5_abs_V=bias,
      U1A_diff_V=a_out+lp,U1B_diff_V=b_out+bias,
      pass_static=max(a_out+lp,b_out+bias)<=.2 and max(a_out,lp,b_out,bias)<=.5)


def result():
    return dict(isolated=parked(),exceptions=[parked(120.),parked(60.,50.),parked(60.,12.5,220.),parked(60.,12.5,370.),parked(320.,12.5,1980.)],
          enable=turn_on(),unpowered=followers(),U1_cases=[followers(.50),followers(1.),followers(.25,1.,4.)])
