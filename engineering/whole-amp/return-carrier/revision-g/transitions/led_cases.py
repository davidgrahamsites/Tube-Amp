"""Independent LT3092 current and limiter corners. SI units unless named otherwise."""
from itertools import product
from math import isclose

# SET nominal ohms, output resistor count, high-side limiter ohms
TOPOLOGIES = {"original":(72100,2,550), "shunt":(72100,2,1/(1/550+1/20000)),
              "raise":(73800,2,550), "raise_shunt":(73800,2,1/(1/550+1/20000)),
              "four":(38100,4,550)}
CASES = {"new":(.005,20,20), "wide":(.01,20,20), "failed":(.02,100,70),
         "extra":(.02,150,100)}


def row(name, case, onset, bulk=792, step=.15, low_led=1.5, parallel=None):
    rs, copies, limiter = TOPOLOGIES[name]
    if parallel is not None:
        copies = parallel
    tolerance, board, bypass = CASES[case]
    i0, i1 = 9.8e-6,10.2e-6
    error = .004+.002+.000010*38
    lo, hi = 1-tolerance,1+tolerance
    v0 = (i0-board*1e-9)*rs*lo-error
    v1 = (i1+board*1e-9)*rs*hi+error
    set_min = i0+v0*copies/(267*hi)
    i_min = set_min - bypass*1e-6-low_led/99000
    i_max = i1+v1*copies/(267*lo)
    v_need = 4*low_led+2+v1+(11+limiter*1.01)*i_max
    i_total = 3+i_max+.0005
    v_at = onset+.15-step-i_total*100/bulk
    return dict(option=name,case=case,Rset_ohm=rs,Rout_ohm=267/copies,Rlim_ohm=limiter,
          SET_low_mV=v0*1000,SET_high_mV=v1*1000,Imin_mA=i_min*1e3,Imax_mA=i_max*1e3,
          IF_spare_uA=(i_min-.005)*1e6,VP_need_V=v_need,VP_100us_V=v_at,margin_mV=(v_at-v_need)*1000,
          time_limit_us=bulk*(onset+.15-step-v_need)/i_total,limit_30_mA=15750/(limiter*.99),
          source_limit_mW=15750*i_max,
          each_limiter_mW=(i_max*limiter*1.01)**2/(4*1089)*1000,each_out_mW=v1**2/(267*lo)*1000,
          max_LED_drop_V=(v_at-v_need)/4+low_led,LED_branch_min_ohm=limiter*.99,
          under_30=15.75/(limiter*.99)<.03,I_pass=i_min>=.005,hold_pass=v_at>=v_need)


def options(x):
    start=x["reserve"]["start_V"]
    output=[row(n,c,start) for n,c in product(TOPOLOGIES,CASES)]
    for item in output:
        if item["option"]=="original" and item["case"]!="extra":
            frozen=x["control"][item["case"]]
            assert isclose(item["Imin_mA"], frozen["IF_min_mA"],abs_tol=1e-10)
            assert isclose(item["VP_need_V"],frozen["supply_min_V"],abs_tol=1e-10)
            assert isclose(item["Imax_mA"]*1e-3,frozen["led_A"],abs_tol=1e-12)
    return output


def faults(x):
    # Single opens, current-source shorts, and second faults use separate paths.
    start=x["reserve"]["start_V"]
    full=row("four","failed",start)
    reduced=row("four","failed",start,parallel=3)
    total=full["Imax_mA"]*.001
    fwd=4*1.5 + full["SET_high_mV"]*.001+2+(11+2200*1.01/3)*total
    p=max(15.75**2*1000*r/(r+s)**2 for r,s in product((1089,1111),repeat=2))
    pass_fault=max((15.75/(1+544.5*sum(1/r for r in resistors)))**2*1000/resistors[0]
                   for resistors in product((267*.98,267*1.02),repeat=4))
    return dict(one_output_open_mA=reduced["Imin_mA"],one_limiter_open_VP_needed=fwd,
                one_limiter_open_margin_V=full["VP_100us_V"]-fwd,
                source_bypass_short_mA=15750/544.5,peak_each_1k1_mW=p,
                source_IN_OUT_short_peak_each_267_mW=pass_fault,
                double_fault_mA=15750*(3/2178+1/1089),double_fault_live_part_mW=15750*15.75/1089,
                U10_upper_mW=15750*total,U10_stress_per_W_C=(125-90)/(15.75*total),
                diode_mW=1500*total,Q1_mW=total**2*10000,Q6_mW=total**2*1000,
                one_limiter_open_pass=fwd<=full["VP_100us_V"])
