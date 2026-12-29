"""Screen supplies ahead of both AC barriers. No powered equipment."""
from itertools import product
from math import sqrt
from pathlib import Path
import runpy
import numpy as np

HERE=Path(__file__).resolve().parent
MODEL=HERE.parents[1]/"rectifier.py"


def supply():
    # Two floating gate supplies per decision channel. Input allowances include
    # conversion loss. Full output current of both converters is not required.
    current=dict(driver_bias_pair=.800,sensors=.028,driver_inputs=.020,
                 ADC_and_controller=.085,supervision_and_links=.035)
    load=sum(current.values())
    lo=5*(1-.025-.0075)-.200
    hi=5*(1+.025+.0075)+.200
    demand=load*hi
    available=10*.8*.75
    assert 4.5<lo<hi<5.5 and demand<available and demand/.65<8
    # Reserve a separate local 680 uF effective shutdown rail through a
    # reverse-blocking switch. 10 mV total forward path and 30 milliohm ESR.
    def remaining(cap,us):
        return 4.60*.996-.010-.030*load-load*us/cap
    good=remaining(680,20)
    lost=remaining(220,20)
    assert good>4.5>lost and 4.60*1.004<lo and remaining(680,684)<4.5
    return dict(budget_A=current,total_A=load,static_V=[lo,hi],demand_W=demand,allocated_W=available,
                at_70C_W=10*.8*.5,input_at_65pct_W=demand/.65,remaining_20us_V=good,
                remaining_220uF_V=lost,remaining_684us_V=remaining(680,684),needs_684us_uF=load*684/(4.60*.996-.010-.030*load-4.5),
                no_gate_load_margin_W=available-demand,
                bus_addition_A=.15,charge_ms=1000*1000e-6*hi/.15,
                high_charge_W=.15*hi,shared_full_charge_W=demand+.15*hi)


def powerup():
    # The output stage starts inhibited regardless of retained software state.
    # Topological latch test. Each step below is an uninterrupted dwell in ms.
    def sequence(inputs):
        state="blocked"
        valid=0
        dwell=0
        for good,reset,length in inputs:
            if not good:
                state="blocked"
                valid=dwell=0
                continue
            if state=="blocked":
                valid+=length
                if valid>=10200:
                    state="release"
                continue
            needed=state=="press"
            if state=="on":
                continue
            dwell=(dwell+length) if reset==needed else 0
            if dwell>=60:
                state={"release":"press","press":"release_again","release_again":"on"}[state]
                dwell=0
        return state=="on"
    clean=[(True,False,10200),(True,False,60),(True,True,60),(True,False,60)]
    assert sequence(clean)
    codes={"fresh":clean, "held":[(True,True,11000),(True,True,60),(True,False,60)],
           "no_press":[(True,False,12000),(True,False,200),(True,False,500)],
           "bounce":clean[:2]+[(True,True,20),(True,False,80)],
           "early": [(True,False,10000)]+clean[1:],
           "held_release":clean[:3]+[(True,True,1000)]}
    results=[]
    direct_reset=0
    forced_remote=0
    for level,gap,left,right in product(("line_latch","rail_A","rail_B","dark_both"),
                                       (1,20,100,1000,30000),codes,codes):
        # The line latch is assumed already asserted for this test. A rail trip
        # inhibits both paths via channel permits. A complete blackout initializes
        # both channels blocked, with no reliance on stored data or a running clock.
        rail_a=level in ("rail_A","dark_both")
        rail_b=level in ("rail_B","dark_both")
        sensed=level=="line_latch"
        # Hard loss starts that channel blocked. A surviving partner must receive
        # the lost-ready indication. Neither channel gets credit for outage time.
        def restart(lost, other_lost, code):
            if lost:
                return sequence(codes[code])
            return sequence(clean+[(not (other_lost or sensed),False,gap)]+codes[code])
        l=restart(rail_a,rail_b,left)
        r=restart(rail_b,rail_a,right)
        direct_reset+=int(rail_a)+int(rail_b)
        forced_remote+=int(rail_a!=rail_b)
        results.append(l and r)
        assert (l and r)==(left==right=="fresh")
    bad=sequence(clean+[(True,False,500)])
    assert bad
    return dict(direct_initializations=direct_reset,partner_resets=forced_remote,dwell_combinations=len(results),fresh=sum(results),blocked=len(results)-sum(results),
                earliest_reset_s=(10200+180-4)/1010,undetected_interruption_can_stay_on=bad)


def obtain():
    solve=runpy.run_path(str(MODEL))["solve"]
    # C and R are sensitivities. Manufacturer gives no guaranteed pulse integral.
    a=np.array(list(product((108,120,132,198,220,242), range(0,180,15),(10,22,47),
                     (.5,9.),(0,59.4,72.6,89.1,99.,108.9),(0,.5,.9),(8.,))))
    rough=solve(a,20)
    items=[]
    pick=set()
    for low,category in product((True,False),("direct","one_short","three")):
        mask=((a[:,0]<160)==low)&np.isin(a[:,4],{"direct":[0],"one_short":[59.4,72.6],"three":[89.1,99.,108.9]}[category])
        ids=np.flatnonzero(mask)
        items.append((low,category,ids))
        for field,values in rough.items():
            f=np.argmin if field in ("min_bulk_V","terminal_Vrms") else np.argmax
            pick.add(int(ids[f(values[ids])]))
    indices=np.array(sorted(pick))
    step5,step25=[solve(a[indices],d) for d in (5,2.5)]
    err=max(float(max((abs(d-step25[k])/np.maximum(1e-9,step25[k]))[a[indices,4]>0])) for k,d in step5.items())
    data={}
    for low,category,ids in items:
        mask=np.isin(indices,ids)
        row={}
        for field,d in rough.items():
            f=min if field in ("min_bulk_V","terminal_Vrms") else max
            row[field]=float(f(f(d[ids]),f(step5[field][mask]),f(step25[field][mask])))
        data.setdefault(120 if low else 220,{})[category]=row
    return dict(rows=len(a),refined=len(indices),max_refined_difference=err,settings=data)


def fuse(model,previous):
    results=[]
    for selector,d in model["settings"].items():
        active=next(r for r in previous["ratings"] if r["selector_V"]==selector and r["branch"]=="AUX")
        fit=d["three"]
        short=d["one_short"]
        assert min(fit["terminal_Vrms"],short["terminal_Vrms"])>85
        # The two primary modules bypass the electronic AUX interrupters.
        # Allow two completely empty charges per module in a 250 ms interval,
        # 50 ms more at steady current and one shorted resistor on one side.
        first=2*fit["all_A2s"]+.05*fit["rms_A"]**2
        second=2*short["all_A2s"]+.05*short["rms_A"]**2
        pilot=sqrt(first)+sqrt(second)
        limits=[]
        for cutoff in (30.,28.5,28.,27.5):
            late=cutoff/.95+.128
            combined=(sqrt(late)+pilot)**2
            limits.append(dict(cutoff=cutoff,carried_A2s=late,combined_A2s=combined,
              spare_A2s=active["budget"]-combined,single_ok=active["highest_single_read"]<cutoff))
        results.append(dict(line_V=selector,low_fuse_budget=.29*.975,modules_A2s=[first,second],
                       together_A2s=pilot**2,with_AUX=limits,
                       additional_pair_peak_A=1.1*selector*sqrt(2)*(1/59.4+1/89.1),
                       pair_rms_A=fit["rms_A"]+short["rms_A"],
                       pair_resistor_heat_W=max(2*fit["dissipation_W"],fit["dissipation_W"]+short["dissipation_W"]),
                       each_heat_W=max(fit["rms_A"],short["rms_A"])**2*36.3,
                       hot_short_A=.9*selector/108.9,
                       short_each_W=(.9*selector/108.9)**2*36.3))
    return results

