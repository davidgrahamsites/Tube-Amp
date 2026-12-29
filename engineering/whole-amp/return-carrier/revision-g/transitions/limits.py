"""Current budgets and pin thresholds. Units are explicit in output keys."""
from itertools import product
from math import exp,isclose


def stopped(x):
    fixed=x["reserve"]["fixed_stopped_uA"]
    # From the existing 15.75 V control sum remove only the unused high SD drive,
    # then bound it with an active 250 mV low output and a possible -0.30 V clamp.
    sd_saved=(15.75-.25-.30)*1e6/100980
    out=[]
    for factor,rev,u2,credit in product((1.,1.1,1.25,1.5,2.,3.,5.),(4.8,15.86,322.,500.),
                                        (0.,30.,100.,300.),(False,True)):
        extra=sd_saved if credit else 0.
        total=fixed-extra+330*factor+rev+u2
        out.append(dict(bank_factor=factor,reverse_uA=rev,U2_uA=u2,SD_low=credit,SD_saving_uA=extra,
            VP_uA=total,spare_uA=3000-total,bank_factor_limit=(3000-fixed+extra-rev-u2)/330.,
            per_cap_limit_uA=(3000-fixed+extra-rev-u2)/4.,pass_three_mA=total<=3000))
    return out


def current(x,led):
    baseline=x["control"]["new"]["led_A"]*1e3
    added=led["Imax_mA"]-baseline
    out=[]
    for row,factor in product(x["steady"]["cases"], (1.,1.5,2.,3.,5.)):
        local=added+.33*(factor-1)
        divider=divider_increment(row["j2_V"])
        increase=local+divider
        amps=row["J2_mA"]+increase
        hard=row["V3_short_increment_mA"]+increase
        normal=row["increment_mA"]+increase
        assert isclose(amps-x["steady"]["base_mA"],normal,abs_tol=1e-10)
        out.append(dict(J2_V=row["j2_V"],drop_V=row["total_drop_V"],VP_V=row["vp_V"],
                        right_on=row["right_on"],play_floor_met=row["play_floor_met"],
                        hot_factor=factor,case=row["case"],J2_mA=amps,VP_mA=row["VP_mA"]+local,
                        RAW_divider_increment_uA=divider*1000,
                        increment_mA=normal,V3_short_increment_mA=hard,margin_39_mA=39-hard,
                        U6_extra_same_raw_W=normal*.001*(24.77068499754-14.5),
                        path_mW=row["total_drop_V"]*(row["VP_mA"]+local)))
    return out


def thermal(x):
    # Reproduce 220 nF estimates before presenting new conditional loaded screens.
    count=0
    for q in x["startup"]:
        if q["nominal_dvdt_nF"]!=220 or q["count"]!=4:
            continue
        rate=q["source_uA"]/(q["retained"]*220)
        amps=1594*rate*.001
        assert isclose(amps*1e3,q["I_cap_mA"])
        assert isclose(15.75*amps,q["peak_linear_W"])
        assert isclose(15.75/rate,q["ramp_ms"])
        count+=1
    assert count==12
    return count


def ovs(revised=True):
    """Alternative three-section divider. Both input currents enter positive away from the tap."""
    rows=[]
    a,b=(433000.,33000.) if revised else (400000.,66000.)
    for top,middle,bottom,ei,oi in product((a*.99,a*1.01),(b*.99,b*1.01),(32670.,33330.),
                                           (-1e-7,1e-7),(-1e-7,1e-7)):
        def pins(v):
            current=(v+ei*(middle+bottom)+oi*bottom)/(top+middle+bottom)
            return v-current*top, (current-ei-oi)*bottom,current
        def sense(i,v):
            return (v-pins(0)[i])/(pins(1)[i]-pins(0)[i])
        rows.append(dict(ENF_low=sense(0,1.076),ENF_high=sense(0,1.116),
                  clear_low=sense(0,.45),clear_high=sense(0,.74),
                  pin_at_EN=pins(sense(0,1.183))[1],pin_at_fall=pins(sense(0,1.076))[1],
                  ENA_low=sense(0,1.183),ENA_high=sense(0,1.223),
                  OVP_low=sense(1,1.183),OVP_high=sense(1,1.223),return_low=sense(1,1.076),
                  return_high=sense(1,1.116),pin_min=pins(14.5)[1],pin_max=pins(15.75)[1],
                  max_current_uA=pins(15.75)[2]*1e6))
    return {k:[min(i[k] for i in rows),max(i[k] for i in rows)] for k in rows[0]}


def startup_pin(x):
    """Assess the low-state comparator threshold. This is independent of gate startup behavior."""
    d=x["control"]["edges"]["reference"]
    lo=9900/(2525000+9900)
    # With 2.0 to 3.4 V supply and 20 uA loading the HCS gates specify 0.1 V low.
    ratio=10100/(198000+10100)
    assert isclose(d["CMD_low_V"],.40*ratio)
    active=[]
    for v in (4.5,5.5,6.2511513258485865,10.,13.1,14.25,15.75):
        safe=(v*lo-.005)/ratio
        max_false=(v/100980+13e-6)/(1/100980+1/44642)
        active.append(dict(VP_V=v,max_cmd_low_V=safe,margin_at_0V4_mV=1000*(v*lo-.005-.4*ratio),
             margin_at_0V1_mV=1000*(v*lo-.005-.1*ratio),
             false_high_upper_V=max_false,indeterminate_or_worse=max_false>.8))
    slow=[]
    for copies,fraction,i in product((1,2),(.5,1.,1.1),(1.15,2.,3.66)):
        rate=i/(220*copies*fraction)
        slow.append(dict(copies=copies,retention=fraction,source_uA=i,ms_to_4V5=4.5/rate,
               ms_4V5_to_6V25=((d["CMD_low_V"]+.005)/lo-4.5)/rate,
               ms_4V5_to_13V10=(13.1-4.5)/rate))
    return dict(V3_min_gate_rating_V=2.,settled_peak_gate_uA=3.4e6/198000,
       settled_low_pin_upper_V=x["control"]["edges"]["SDZ_MUTE"]["low_V"][1],
       min_R11_ohm=100980,extra_gate_leak_room_uA=20-3.4e6/198000,cases=active,linear=slow)


def va_hot(x):
    ma=x["control"]["VA"]["total_mA"]
    prior=x["safety"]["amplifier"]["worst"]
    worst_r=503.99*2/3
    start=x["control"]["VA"]["fall_peak_start_V"]
    out=[]
    for factor in (1.,2.,3.,4.,5.,8.,10.):
        # Explicit extra leakage above 5 x 50 uA. Keep the earlier independent margin.
        current=ma+.25*(factor-1)
        duration=240*(start-5.5)/current
        final=prior["floor_V"]+(8.1-prior["floor_V"])*exp(-(duration-1)/1000/prior["tau_s"])
        v=14.5-1.25-current*.001*worst_r
        out.append(dict(factor=factor,load_mA=current,steady_V=v,
           VA_ready=v>=x["safety"]["VA"]["rise_V"][1],hold_ms=duration,end_C2_mV=1e3*final,
           clear_success=final<=.05))
    assert isclose(out[0]["end_C2_mV"],x["control"]["VA"]["end_mV"])
    return out


def divider_increment(v):
    # Original active-feed uses 495k and a full 100 nA. Charge two such terms for the revised divider.
    return v/494.01+.0002-v/495.-.0001
