"""Independent two-channel line watchdog and RMS heating gate. SI units unless noted."""
import math
from itertools import product

LINE_POINTS=[(v,60 if v<160 else 50) for v in (108,120,132,198,220,242)]
GAPS_US=(50,100,200,250,300,400,500,600,650,700,750,1000,5000,15000,20000,25000,40000,60000)
LIMIT_A=80
ERR=.05
OPEN_US=20
WINDOW=.250


def blind():
    # Use threshold incl. divider error, noise, leakage and comparator offset.
    trials={}
    clean=[]
    worst=0
    for gap in GAPS_US:
        trials[gap]={"cleared":0,"blind":0}
    for (v,f),tol,threshold in product(LINE_POINTS,[.99,1.01],[8,14]):
        # Maximum contiguous below-threshold duration for a complete sine.
        theta=math.asin(threshold/(math.sqrt(2)*v))
        d=1e6/(2*math.pi*f)
        zero=2*theta*d
        # 650 us command timer. One missed 2 us sample and 5 us front end.
        earliest=649/tol
        late=650/tol+2+5+OPEN_US
        assert zero<earliest
        clean.append(zero)
        worst=max(worst,late)
        for phase in range(180):
            angle=math.radians(phase)
            # If the gap begins inside the zero window, credit only elapsed time.
            used=((angle+theta)%math.pi)*d
            if used>zero:
                used=0
            for gap in trials:
                group=trials[gap]
                if late-used<=gap:
                    group["cleared"]+=1
                else:
                    group["blind"]+=1
    assert trials[500]["blind"] and trials[700]["blind"]==0
    assert all(v["blind"]==0 for g,v in trials.items() if g>=1000)
    # An induced or still-present voltage above threshold defeats the line guard.
    wrong=2*math.asin(20/(108*math.sqrt(2)))*1e6/(2*math.pi*60)
    assert wrong>649/1.01
    return dict(max_zero_us=max(clean), cutoff_us=worst,
                cases=sum(sum(v.values()) for v in trials.values()), by_gap_us=trials,
                wrong_20V_clean_us=wrong, residual_16V_detected=False)


def route(selector, branch, record):
    # T1 may use the larger limit only with separately verified low-line agreement.
    threshold=30 if branch else 26 if selector==120 else 10.4
    j=record["branches_A2s"][branch]
    budget=record["budgets_A2s"][branch]
    run=record["working_aux_A" if branch else "working_main_A"]
    # Retain one complete event plus 150 ms steady load. Try the upper indication.
    one=(j+run**2*(WINDOW-.1))*(1+ERR)
    late=threshold/(1-ERR)+LIMIT_A**2*OPEN_US*1e-6
    available=budget-threshold/(1-ERR)
    assert one<threshold and late<budget
    # For any two actual 100 ms envelopes no more than 40 ms apart, a slow
    # observation boundary fits even when the rolling clock is 1% fast.
    assert .2+.040<WINDOW/1.01
    solved=min(2*j,late)
    controls=[]
    for peak,err,delay in product((80,120,250),(.05,.10,.20),(20,100,500)):
        bound=threshold/(1-err)+peak**2*delay*1e-6
        controls.append(dict(peak_A=peak,error=err,us=delay,bound=bound,inside=bound<=budget))
    return dict(selector_V=selector,branch="AUX" if branch else "T1",limit=threshold,
                event=j,budget=budget,highest_single_read=one,latest_true=late,
                spare=budget-late,maximum_total_delay_us=available/LIMIT_A**2*1e6,
                max_steady_A=math.sqrt((threshold/(1+ERR)-j)/.15),
                two_unprotected=2*j,two_limited=solved,after_first_remaining=late-j,
                tests=len(controls),adverse_fail=sum(not x["inside"] for x in controls),
                half_ms=next(x["bound"] for x in controls if (x["peak_A"],x["error"],x["us"])==(80,.05,500)))


def pulses(branch):
    # Time-domain controls. Compress each envelope into a rectangular packet of
    # identical energy, or spread it as a half sine over 100 ms. A final sampled
    # threshold crossing may wait 2 us, then 18 us through detection and turnoff.
    import numpy as np
    j=branch["event"]
    p=branch["limit"]
    tests=[]
    for shape,step in product(("compressed","sine"),(2,1)):
        dt=step*1e-6
        n=round(.100/dt)
        t=(np.arange(n)+.5)*dt
        count=math.ceil(j/(80**2*dt))
        wave=np.where(np.arange(n)<count,math.sqrt(j/(count*dt)),0) if shape=="compressed" else np.sqrt(20*j)*np.sin(math.pi*t/.1)
        event=np.cumsum(wave**2)*dt
        assert max(wave)<=80 and abs(event[-1]-j)<1e-7
        for gap,gain in product((.0002,.001,.005,.015,.020,.025,.040),(.95,1,1.05)):
            # There is no input current in the gap. Keep all earlier samples.
            assert .2+gap<WINDOW/1.01
            assert j*gain<p
            ix=int(np.searchsorted((j+event)*gain,p))
            end=min(n-1,ix+18//step)
            actual=j+event[end]
            assert actual<=branch["budget"] and actual<=branch["latest_true"]+1e-7
            tests.append((float(actual),ix<n,step))
    return dict(cases=len(tests),crossings=sum(x[1] for x in tests),
                largest=max(x[0] for x in tests),max_step_difference=max(abs(a[0]-b[0]) for s in (0,42)
                for a,b in zip(tests[s:s+21],tests[s+21:s+42])))


def failures(records):
    # Each leg has its own current sensor, line timer, latch and bilateral barrier.
    # A failed high sensor means low indication of risk or a permissive output.
    faults=["normal","line_blind","energy_blind","switch_short","lost_power","gate_stuck_on"]
    normal=[0,0]
    common=[]
    for branch in records:
        for gap,i,j in product((.0001,.001,.025),faults,faults):
            def path(fault):
                if fault=="lost_power":
                    return 0.
                if fault in ("switch_short","gate_stuck_on"):
                    return branch["two_unprotected"]
                if gap>=.000700 and fault!="line_blind":
                    return branch["event"]
                if fault!="energy_blind":
                    return branch["two_limited"]
                return branch["two_unprotected"]
            e=min(path(i),path(j))
            ok=e<=branch["budget"]
            if i=="normal" or j=="normal":
                normal[int(not ok)]+=1
            elif not ok:
                common.append((i,j))
    assert normal[1]==0 and common
    # Under the wrong low-line indication, a 3.15 A fuse loses protection.
    high=records[2]
    wrong=min(26/.95+.128,high["two_unprotected"])
    assert wrong>high["budget"]
    return dict(all_cases=len(records)*3*len(faults)**2,healthy_and_one=sum(normal),
                healthy_and_one_failed=normal[1],paired_exceedances=len(common),
                wrong_threshold_A2s=wrong,
                long_undetected_gap_s=.35,long_pair_exceeds=sum(x["two_unprotected"]>x["budget"] for x in records))

