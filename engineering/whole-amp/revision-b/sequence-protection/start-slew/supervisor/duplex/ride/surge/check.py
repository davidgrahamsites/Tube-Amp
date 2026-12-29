"""Coordinate cold-start comparisons with losses, contact limits and restart controls."""
from hashlib import sha256
import argparse
import json
from math import sqrt
from pathlib import Path
import numpy as np
import gate
import split
import rectifier

HERE = Path(__file__).resolve().parent
SIM = HERE.parents[6] / "simulation"
FILES = {"fuse":SIM/"inlet-fuse-screen.json", "selector":SIM/"mains-selector-part.json",
         "fault":SIM/"inlet-fault-coordination.json", "make":SIM/"primary-make.json",
         "prior":SIM.parent/"tools/check_primary_start_proof.py", "power":HERE.parent/"evidence/power.json",
         "trace":HERE/"evidence/trace.json"}
DEST = HERE / "evidence/result.json"


def trace_result(data):
    readings = data["column_top_bottom"]
    x = np.arange(100,481)
    top, bottom = [np.interp(x,list(map(int, readings)),[v[k] for v in readings.values()]) for k in (0,1)]
    ctr = (top+bottom)/2
    zero = np.median(ctr[(x<260)|(x>450)])
    amp = (zero-ctr)*.2
    lo = np.maximum(0,(zero-1-bottom)*10/50.25)
    hi = np.maximum(abs(zero-top),abs(zero-bottom))*10/49.75 + 10/49.75
    area = np.trapezoid(amp**2,dx=8e-6)
    upper = np.trapezoid(hi**2,dx=400e-6/49.75)
    lower = np.trapezoid(lo**2,dx=400e-6/50.25)
    assert data["report_A"] == 62.2 and abs(max(amp)-62.2)<2 and lower<area<upper
    return dict(columns=len(readings), interpolated=sorted(set(map(int,x))-set(map(int,readings))),
                zero=zero, duration_ms=3.04, peak_A=max(amp), integral_A2s=area,
                raster_A2s=[lower,upper], scaled_A2s=upper*(65/max(amp))**2)


def states(mode, control, source, screen, direct):
    selector=mode["selector_V"]
    small=selector==120
    typical=1.40 if small else .85
    t1=mode["T1_overdrive_high_line_Arms"]
    t2=mode["T2_reflected_load_screen_Arms"]
    run=t1+t2+typical
    assert control["setting_V"]==selector and abs(control["T1_A"]-t1)<1e-8
    primary=[r for r in source["make"]["rows"]+source["make"]["refined_5us"] if r["nominal_V"]==selector]
    t1_i2t=max([r["first_100ms_i2t_A2s"] for r in primary]+
                [r["fine"]["first_100ms_i2t_A2s"] for r in mode["refined_energy_cases"]])
    t1_peak=max(r["peak_A"] for r in primary)
    t2_i2t=mode["T2_bank_A2s"]
    data=screen["settings"][selector]
    checks=[]
    for fuse in source["fault"]["rows"]:
        if fuse["selector_V"]!=selector:
            continue
        size=fuse["rated_A"]
        budget=fuse["cold_start_comparison_budget_A2s"]
        row=next(d for d in mode["candidates"] if d["rating_A"]==size)
        assert abs(row["nominal_melting_A2s"]*.29-budget)<1e-8
        part=[]
        for name,v in data.items():
            # Retain the two adverse 100 ms windows even with delayed permission.
            # Include full T2 active load in each and LRS load during the T1 event.
            start=sqrt(t2_i2t)+sqrt(v["all_A2s"])+t2*sqrt(.1)
            later=sqrt(t1_i2t)+(t2+v["rms_A"])*sqrt(.1)
            energy=start**2+later**2
            spare=budget-energy
            # Equal extra RMS in both windows. Solve the positive root, if any.
            x=(sqrt(max(0,(start+later)**2+2*spare))-(start+later))/2
            part.append(dict(trial=name,start_A2s=start**2,later_A2s=later**2,total_A2s=energy,
                 spare_A2s=spare,extra_each_Arms=max(0,x)/sqrt(.1),
                 extra_point1_A2s=(start+.1*sqrt(.1))**2+(later+.1*sqrt(.1))**2,
                 all_at_once_A2s=(start+sqrt(t1_i2t))**2, two_quick_A2s=2*energy,
                 before_main_peak_A=v["peak_A"]+mode["T2_bank_peak_A"]))
        item=dict(rating_A=size, budget_A2s=budget, rated_drop_loss_W=fuse["fuse_max_W_at_rated_current"],
             required_temperature_factor=run/(size*.75), hot_example_75pct_A=size*.75*.75,
             half_winding_min_multiple=min(w["fuse_multiple_from_T1_branch"] for w in fuse["winding_faults"]),
             low_line_loop_at_10x_ohm=fuse["opening"][-1]["total_loop_at_low_line_ohm"],
             breaking_floor_ohm=fuse["min_total_primary_loop_ohm_for_1500A_at_high_line"],
             trials=part)
        if not small:
            item["CB342_style_A2s"]={k:mode["known_disjoint_100ms_A2s"]-t2_i2t+
                     (sqrt(t2_i2t)+sqrt(direct[k]))**2 for k in ("integral_A2s","scaled_A2s")}
        checks.append(item)
    chosen=checks[-1]
    assert chosen["rating_A"]==(6.3 if small else 4) and chosen["hot_example_75pct_A"]>run
    for d in chosen["trials"]:
        if d["trial"] in ("single_short","proposed"):
            assert d["extra_point1_A2s"] < chosen["budget_A2s"] < d["all_at_once_A2s"]
    if not small:
        assert chosen["trials"][1]["spare_A2s"]<0 and checks[0]["trials"][-1]["spare_A2s"]<0
        assert chosen["CB342_style_A2s"]["scaled_A2s"]>chosen["budget_A2s"]
    assert data["proposed"]["terminal_Vrms"]>85 and data["proposed"]["min_bulk_V"]>100
    peak=sqrt(2)*1.1*selector
    return dict(selector_V=selector,T1_A2s=t1_i2t,T2_A2s=t2_i2t,T1_peak_A=t1_peak,
                T1_max_cycle_A=max(r["max_cycle_Arms"] for r in primary),T2_peak_A=mode["T2_bank_peak_A"],
                T1_run_A=t1,T2_run_A=t2,typical_input_A=typical,run_total_A=run,
                selector_W=control["inferred_per_pole_ohm"]*(2*run**2+3*t1**2+2*t2**2),
                ideal_resistor_peak_A=[peak/(5.6*.9*n) for n in (4,3)],
                fuses=checks)


def run():
    source={k:json.loads(v.read_text()) for k,v in FILES.items() if k!="prior"}
    assert abs(source["power"]["planning_limits_W_A"][1][0]-30.72)<1e-6
    assert max(d["third_drive"]["W"] for d in source["power"]["states"])/.75 < 34
    assert 30.72/.75<41
    trace=trace_result(source["trace"])
    gate_result=gate.run(FILES["prior"])
    screen=rectifier.matrix()
    cases=[states(mode,c,source,screen,trace) for mode,c in zip(source["fuse"]["modes"],source["selector"]["load_screen"])]
    assert all(v<.003 for v in screen["with_resistors_relative"].values())
    worst=max(row["rms_A"] for g in screen["settings"].values() for n,row in g.items()
              if n in ("proposed","single_short"))
    stress=max(row["first_10ms_A2s"] for g in screen["settings"].values() for n,row in g.items()
              if n in ("proposed","single_short"))
    thermal=dict(each_ohm_max=6.16, guarded_each_W=worst**2*6.16, first_10ms_each_J=stress*6.16,
                 each_at_1p4_W=1.4**2*6.16, hot_current_limit_A=sqrt(8.4/6.16),
                 input_limit_difference_A=sqrt(8.4/6.16)-worst)
    assert thermal["guarded_each_W"]<8.4<thermal["each_at_1p4_W"]
    return dict(task="FB-512",hardware_verified=False,trace=trace,model=screen,modes=cases,
             thermal=thermal,timing=gate_result,split=[split.evaluate(x,source) for x in cases],
             protection=split.thermal(),mitigation=split.mitigation(thermal),
             source_sha256={k:sha256(v.read_bytes()).hexdigest() for k,v in FILES.items()})


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--check",action="store_true")
    r=run()
    text=json.dumps(r,indent=1,allow_nan=False,default=float)+"\n"
    if cli.parse_args().save:
        DEST.write_text(text)
    if text!=DEST.read_text():
        raise SystemExit("Input or result changed. Check source and environment.")
    print(r["trace"],r["timing"],r["thermal"])
    for m in r["modes"]:
        print({k:v for k,v in m.items() if k!="fuses"})
        for f in m["fuses"]:
            print({k:v for k,v in f.items() if k!="trials"})
            print([(d["trial"],round(d["total_A2s"],4)) for d in f["trials"]])
            print(f["trials"][-2:])

