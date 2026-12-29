"""Analytical first-order cold charge. Time in seconds. No switching macromodel."""
from itertools import product
from math import expm1, log, sqrt
from limits import ovs


def uvlo():
    """Independent divider tolerance and both signs of the EN bias current."""
    ends={}
    for mode,limits in [("on",(1.183,1.223)),("off",(1.076,1.116)),("clear",(.45,.74))]:
        values=[v*(1+top/bottom)+top*i for v,top,bottom,i in
                product(limits,(396000,404000),(99000,101000),(-1e-7,1e-7))]
        ends[mode]=[min(values),max(values)]
    return ends


def va_profile(final, tr, capacitance, r, diode, load):
    """Solve C dv/dt=(J2-D-v)/R-load after a linear input clears the load floor."""
    steady=final-diode-load*r
    tau=r*capacitance
    start=tr*(diode+load*r)/final
    def charging(t):
        if t<=start:
            return 0.
        run=t-start
        return (run+tau*expm1(-run/tau))*final/tr
    knee=charging(tr)
    def volts(t):
        if t<=tr:
            return charging(t)
        return knee-(steady-knee)*expm1(-(t-tr)/tau)
    def threshold(goal):
        if steady<=goal:
            return None
        if goal>=knee:
            return tr+tau*log((steady-knee)/(steady-goal))
        a,b=0.,tr
        for _ in range(52):
            mid=(a+b)*.5
            if volts(mid)<goal:
                a=mid
            else:
                b=mid
        return b
    return volts, threshold, steady


def vp_profile(v, tr, drop, slew, start):
    """VP cannot outrun either the rising input or the U5 slew reference."""
    peak=v-drop
    def source(t):
        return v if tr==0 else v*min(1,t/tr)
    def voltage(t):
        return max(0.,min(source(t)-drop, slew*(t-start)))
    def threshold(goal):
        if goal>peak:
            return None
        return max(start+goal/slew,tr*(goal+drop)/v)
    end=threshold(peak)
    events={0.,tr,start,end}
    if tr and slew>v/tr:
        cross=(slew*start-drop)/(slew-v/tr)
        if start<cross<tr:
            events.add(cross)
    return source,voltage,threshold,sorted(events)


def v3_ready(events,vp,load,charge,frac,r=5151.):
    """Conditional readiness from a fraction of current above the 4.8 V input reserve."""
    threshold=4.8+r*load/frac
    debt=charge
    for a,b in zip(events,events[1:]):
        if vp(b)<=threshold:
            continue
        slope=(vp(b)-vp(a))/(b-a)
        if vp(a)<threshold:
            a+=(threshold-vp(a))/slope
        current=max(0.,(vp(a)-threshold)*frac/r)
        rise=slope*frac/r
        dq=(b-a)*(current+.5*rise*(b-a))
        if debt<=dq:
            return a+2*debt/(current+sqrt(current**2+2*rise*debt))
        debt-=dq
    excess=(vp(events[-1])-threshold)*frac/r
    return None if excess<=0 else events[-1]+debt/excess


def cold(x,v,tr,face,retained,source_uA,delay,copies=1):
    hard=face=="peak"
    cva,r,diode=(600.48e-6,2*494.01/3,0.) if hard else (600.48e-6,2*503.99/3,1.25)
    load=x["control"]["VA"]["total_mA"]*.001
    limit=x["steady"]["base_mA"]+39
    cap=.001594
    uv=uvlo()["on"][0 if hard else 1]
    if copies==2:
        bounds=ovs()
        uv=bounds["ENA_low"][0] if hard else bounds["ENA_high"][1]
    start=tr*uv/v+delay
    drop=.03 if hard else .25
    slew=1e3*source_uA/(220*copies*retained)
    raw,vp,when,events=vp_profile(v,tr,drop,slew,start)
    va,reach,final=va_profile(v,tr,cva,r,diode,load)
    times=[when(x["safety"]["VP"]["rise_V"][1]),reach(x["safety"]["VA"]["rise_V"][1]),
           tr*x["control"]["RAW"]["rise_V"][1]/v,when(14.25)]
    ctrl=x["two"]["V3_feed_mA"]*.001
    charge=x["two"]["V3_max_cap_uF"]*1e-6*3.4+4.8*1.2e-6
    ready=[v3_ready(events,vp,ctrl,charge,f) for f in (.60,.75,1.)]
    valid=max(times+[ready[1]]) if None not in times+[ready[1]] else None
    # Uniform ceiling on stopped VP draws. Add the V3 direct-feed excess once.
    standby=.003+max(0.,(v-drop)/5049-ctrl)
    iq=.000612
    divider=(v/494010+2e-7 if copies==2 else v/495000+1e-7)
    other=iq+divider+v/(349800*.99)
    peak=energy=pcap=pload=peak_clean=aligned=uncommanded=0.
    points=set(events)
    for level in [4.5,6.2511513258485865,6.41,10.,13.1]:
        points.add(when(level))
    points=sorted(points)
    for a,b in zip(points,points[1:]):
        slope=(vp(b)-vp(a))/(b-a)
        amps=cap*slope
        cn=1.2e-6*v/tr if tr>0 and b<=tr else 0.
        # VA current increases until tr, then decreases. Interval endpoints include one-sided steps.
        va_i=max(max(0.,raw(t)-diode-va(t))/r for t in (a,b))
        cost=other+va_i+amps+standby
        peak=max(peak,cost+cn)
        local=cost+cn-standby+.003+max(0.,vp(b)/5049-ctrl)
        aligned=max(aligned,local)
        uncommanded=max(uncommanded,local+(.023 if vp(a)>=4.5-1e-9 else 0.))
        peak_clean=max(peak_clean,cost)
        diff=max(raw(t)-vp(t) for t in (a,b))
        pcap=max(pcap,amps*diff)
        pload=max(pload,(amps+standby)*diff+iq*v)
        energy+=amps*(b-a)*.5*sum(raw(t)-vp(t) for t in (a,b))
    # The direct input ceramic is not charged through U5. A mathematical step has no finite input peak.
    va_peak=(v-diode-va(tr))/r
    return dict(J2_V=v,copies=copies,rise_ms=tr*1e3,face=face,retained=retained,IdVdt_uA=source_uA,
        delay_ms=delay*1e3,rate_V_ms=slew/1e3,VA_steady_V=final,
        VA_input_peak_mA=va_peak*1000,VA_start_peak_each_mW=va_peak**2*r*1e3/6,
        VP_input_peak_mA=cap*slew*1000,VP_full_ms=events[-1]*1000,
        U5_peak_cap_W=pcap,U5_screen_W=pload,U5_cap_energy_mJ=energy*1000,
        U5_cap_average_W=energy/(events[-1]-start),J2_ex_C30_peak_mA=peak_clean*1000,
        J2_aligned_mA=aligned*1e3 if tr else None,J2_uncommanded_mA=uncommanded*1e3 if tr else None,
        J2_peak_mA=peak*1000 if tr else None,margin_mA=limit-peak*1000 if tr else None,
        VP_monitor_ms=times[0]*1000,VA_monitor_ms=times[1]*1000,
        V3_60_ms=None if ready[0] is None else ready[0]*1e3,
        V3_75_ms=None if ready[1] is None else ready[1]*1e3,V3_full_ms=ready[2]*1e3,
        eligible_75_ms=None if valid is None else valid*1000,
        bridge_4V5_ms=when(4.5)*1000,bridge_6V25_ms=when(6.2511513258485865)*1000)


def cold_rows(x):
    return [cold(x,*point) for point in product((14.5,15.,15.4,15.75),(0.,.001,.01,.1,1.,5.),
        ("peak","late"),(.50,.80,1.,1.10),(1.15,2.,2.34,3.66),(0.,.25),(1,2))]


def raw_step(v=15.75):
    return [dict(rise_us=us,J2_C30_mA=1.2*v*1000/us,charge_uC=1.2*v,
                 energy_mJ=.0006*v*v) for us in (1,10,100,1000,10000)]


def receiver(x):
    load=x["two"]["V3_feed_mA"]
    return [dict(volts=v,min_fraction=load*5.151/(v-4.8),full_mA=(v-4.8)/5.151,
                 ideal_net_mA=(v-4.8)/5.151-load)
            for v in (11.9341,13.1,14.25,15.,15.75)]
