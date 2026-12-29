"""Interruption, reverse-block recovery, and repeated capacitor depletion."""
from itertools import product
from math import exp, isclose
from limits import divider_increment


def windows(x, option):
    f=x["reserve"]
    starts=f["start_V"]
    thresholds=[option["VP_need_V"],10.,4.5]
    extra=.0005+option["Imax_mA"]*.001
    rows=[]
    # Replace the earlier total 150 mV step before sweeping an alternative step.
    for n,loss,delay,retained in product((3,4),(.15,.25,.35,.50),(0,1,5,10,20,50),(.6,.8)):
        total=3+extra
        cap=n*330*retained
        start=starts+.15-loss
        t=(100,300,600)
        voltage=[start-total*(us+delay)/cap for us in t]
        margin=[v-r for v,r in zip(voltage,thresholds)]
        spare=min((start-g)*cap/total-us for g,us in zip(thresholds,t))
        rows.append(dict(bank=n,retained=retained,step_V=loss,extra_us=delay,VP_start_V=start,
              total_A=total,cap_uF=cap,V100=voltage[0],V300=voltage[1],V600=voltage[2],
              reserve_mV=1e3*min(margin),passed=min(margin)>=0,max_extra_us=spare,
              max_extra_mohm=1e3*min(margin)/total))
    return rows


def verify_prior(x):
    evidence=x["reserve"]
    for row in evidence["cases"]:
        cap=row["nominal_uF"]*row["fraction"]
        for t,v in zip((100,300,600),row["after_V"]):
            assert isclose((row["start_V"]-v)*cap,row["current_A"]*(t+row["extra_us"]),abs_tol=1e-9)
    return len(evidence["cases"])


def recovery(x):
    """Evaluate instantaneous reclose current bounds for a zero-inductance Thevenin loop."""
    out=[]
    allocation=x["steady"]["base_mA"]+39
    # Max RON does not upper-bound current. Use full-loop test values.
    for cap,delta,loop in product((792,1594),(.125,.25,.5,1.,3.,6.),(.05,.1,.25,.5,1.,2.)):
        current=delta/loop
        energy=cap*delta**2*.0005
        out.append(dict(cap_uF=cap,delta_V=delta,loop_ohm=loop,initial_A=current,
              mean_50us_A=current*(1-exp(-50/(loop*cap)))*loop*cap/50,
              loop_mJ=energy,U5_if_44m85_mJ=energy*.04485/loop,
              tau_us=cap*loop,above_DC_screen=current*1000>allocation,
              above_continuous=current>5.5,above_typ_fast_trip=current>21.9))
    return out


def repetitions(x, option):
    """Repeated 3 A draw with an optimistic current-limited refill and a persistent load."""
    rows=[]
    cap=792.
    amps=3.0005+option["Imax_mA"]*.001
    v0=x["reserve"]["start_V"]
    for draw,gap,other in product((100.,300.,600.),(1000.,10000.,30000.,100000.,500000.),
                                   (.003,x["steady"]["peak_play"]["J2_mA"]*.001+option["Imax_mA"]*.001-x["control"]["new"]["led_A"]+divider_increment(x["steady"]["peak_play"]["j2_V"])*.001)):
        supply=(x["steady"]["base_mA"]+39)*.001
        spare=supply-other
        removed=draw*amps
        debt=0.
        failure=None
        # Rebuild the specified drop once per hit. No detector or latch reset is credited.
        for j in range(1,101):
            if any(v0-(debt+t*amps)/cap<floor for t,floor in
                   ((100.,option["VP_need_V"]),(300.,10.),(600.,4.5)) if t<=draw):
                failure=j
                break
            debt=max(0.,debt+removed-spare*gap)
        rows.append(dict(draw_us=draw,recharge_us=gap,load_mA=other*1000,
             spare_mA=spare*1000,min_refill_ms=removed/spare*.001,first_failed_hit=failure,
             observed_hits=failure if failure is not None else 100))
    return rows


def va_repeat(x):
    """Conservative held VA. After restoration allow the analog reservoir to recharge."""
    data=x["control"]["VA"]
    ma=data["total_mA"]
    out=[]
    for c,off,on in product((240.,300.,600.),(1.,12.,50.,100.,150.),(5.,50.,200.,1000.)):
        resistance=2*503.99/3
        steady=14.5-1.25-ma*.001*resistance
        v=steady
        first=None
        for n in range(1,101):
            low=v-off*ma/c
            if low<5.5:
                first=n
                break
            v=steady-(steady-low)*exp(-1000*on/(c*resistance))
        out.append(dict(C_uF=c,off_ms=off,between_ms=on,failed_hit=first,
             last_low_V=low,first_step_V=ma*off/c,last_start_V=low+ma*off/c,
             observed_hits=first if first is not None else 100))
    return out
