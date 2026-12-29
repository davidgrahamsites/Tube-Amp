"""Independent RC solution and calibration-error trials for the reserve-charge proof."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np

from bias_reserve_measurement import (CAP_SENSE, SHUNT_SENSE, RSH, VREF, VERR, SHUNT_ERR,
                                     PARASITIC_A, capacitance, decision)

OUT = Path(__file__).resolve().parents[1]/"simulation/bias-reserve-limits.json"


def capacitor(u0, g, a, c, t):
    equilibrium=a/g
    return equilibrium+(u0-equilibrium)*np.exp(-t*g/(c*1e-6))


def fixture(ug, c, rb, rs, load, leak, t):
    # Eliminate the shunt node with its own input divider by Thevenin reduction.
    rsense=SHUNT_SENSE
    ground_r=rs*rsense/(rs+rsense)
    target=-VREF*rs/(rs+rsense)
    g0=1/rb+1/CAP_SENSE
    a0=ug/rb-VREF/CAP_SENSE-leak
    u0=a0/g0
    combined=load+ground_r
    pulse=capacitor(u0,g0+1/combined,a0+target/combined,c,t)
    current=(pulse-target)/combined
    shunt=target+current*ground_r
    return u0,pulse,shunt


def measurement_trials():
    times=np.arange(.005,.045+.00001,.00025)
    counts={}
    worst={}
    for c in (.1,2.2,6.8,7.9,8.,9.,10.,11.,12.,15.):
        seen=[]; bounds_missed=0; ready_count=0; total=0; low_pre=0
        # ±20 µA parasitic on the capacitor itself. The previous warm amp
        # separately applies +20 µA at the grid supply, on the other side of Rbranch.
        for ug,kb,ks,kl,leak in product((36.5,40.),(.99,1.01),(.999,1.001),
                                         (.99,1.01),(-PARASITIC_A,0.,PARASITIC_A)):
            u0,cap,shunt=fixture(ug,c,100000*kb,RSH*ks,20000*kl+2.,leak,times)
            for sign in (-1,1):
                # Opposite endpoint errors stress the drop estimate. Bias the
                # current and refill readings in the corresponding direction.
                observed_cap=cap+sign*VERR*np.linspace(1,-1,len(times))
                observed_grid=np.full(len(times),ug+sign*VERR)
                observed_shunt=shunt-sign*SHUNT_ERR
                b=capacitance(times,observed_grid,observed_cap,observed_shunt)
                result=decision([ug,ug,u0],0.,[observed_grid,observed_grid,observed_cap,observed_shunt],b,True)
                total+=1; ready_count+=result=="reserve ready"; low_pre+=result=="reject initial voltage"
                if b:
                    seen.append((b["lower_uF"],b["upper_uF"]))
                    if b["lower_uF"]>c+1e-5 or b["upper_uF"]<c-1e-5: bounds_missed+=1
            if c==10. and ug==40. and kb==1.01 and ks==1.001 and kl==1.01 and leak==0:
                worst["nominal_trace"]={"t_ms":(times*1000).tolist(),"cap_V":cap.tolist(),"shunt_V":shunt.tolist()}
        counts[str(c)]=dict(cases=total,ready=ready_count,low_initial=low_pre,
                            interval_misses=bounds_missed,
                            lower_range_uF=[min(x[0] for x in seen),max(x[0] for x in seen)] if seen else None,
                            upper_range_uF=[min(x[1] for x in seen),max(x[1] for x in seen)] if seen else None)
    return counts,worst


def sequence_cases():
    # Time starts when the isolated fixture grid source steps to its stated
    # magnitude. These are conditional charging times, not mains-on delays.
    rows=[]
    for ug,c,initial,rb in product((36.5,38.,40.),(8.,9.,10.,11.,12.),(0.,25.,36.),(99000.,101000.)):
        g=1/rb+1/CAP_SENSE; a=ug/rb-VREF/CAP_SENSE
        eq=a/g; threshold=35.+VERR
        if eq<=threshold:raise ValueError("Source cannot charge the reserve")
        charge=0. if initial>=threshold else -c*1e-6/g*np.log((eq-threshold)/(eq-initial))
        start=capacitor(initial,g,a,c,charge+.05)
        rg=RSH*SHUNT_SENSE/(RSH+SHUNT_SENSE)
        pulse_end=capacitor(start,g+1/(20002.+rg),a+(-VREF*RSH/(RSH+SHUNT_SENSE))/(20002.+rg),c,.050)
        recover=0. if pulse_end>=threshold else -c*1e-6/g*np.log((eq-threshold)/(eq-pulse_end))
        rows.append(dict(grid_V=ug,C_uF=c,start_cap_V=initial,branch_ohm=rb,charge_s=float(charge),
                         pre_dwell_s=.050,pulse_s=.050,post_charge_s=float(recover),post_dwell_s=.050,
                         earliest_if_proof_passes_s=float(charge+.05+.05+recover+.05)))
    return rows


if __name__=="__main__":
    counts,example=measurement_trials()
    assert all(q["interval_misses"]==0 for q in counts.values()),counts
    assert all(counts[str(c)]["ready"]==0 for c in (.1,2.2,6.8,7.9))
    deps=(Path(__file__),Path(__file__).with_name("bias_reserve_measurement.py"))
    result=dict(checkpoint="CB-438",hardware_verified=False,measurement=counts,example=example,
                sequence=sequence_cases(),source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in deps})
    OUT.write_text(json.dumps(result,indent=1,allow_nan=False)+"\n")
    for key,q in counts.items():print(key,q["ready"],q["cases"],q["low_initial"],q["lower_range_uF"])
