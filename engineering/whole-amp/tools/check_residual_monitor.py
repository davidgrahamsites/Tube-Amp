"""CB-440. Bound a signed low-voltage indication and test independent pickups."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np

SIM = Path(__file__).resolve().parents[1]/"simulation"
NODES = ("b_main","mid","b_screen","screen_limited")
HIGH, LOW, REF = 12e6, 20e3, 1.65
K = 1+HIGH/LOW
RTOL, GTOL, RERR, VERR, LEAK = .001+25e-6*75, .005, .010, .0006, 25e-9
STEP = .00025


def corners():
    # Signed errors and independently opposing resistor endpoints. Leakage is
    # positive when drawn away from the tap. Voltages refer to the audio return.
    for a,b,g,ref,offset,current in product((-1,1), repeat=6):
        yield (HIGH*(1+a*RTOL),LOW*(1+b*RTOL),1+g*GTOL,REF+ref*RERR,offset*VERR,current*LEAK)


def rail_from_indication(indicated,corner):
    high,low,gain,ref,offset,leak = corner
    adc=(indicated-REF)/K
    return ref+(1+high/low)*(adc-offset)/gain+high*leak


def adc_for_rail(v,corner):
    high,low,gain,ref,offset,leak=corner
    return gain*(v-ref-high*leak)/(1+high/low)+offset


def low(volts):
    # Four grounded measurements. The upper capacitor is the difference of
    # two independent measurements and needs twice the error allowance.
    return bool(np.max(np.abs(volts)) <= 4.0 and abs(volts[0]-volts[1])<=3.0)


def apply_fault(v,n,fault):
    y=np.array(v,float)
    if fault in ("pickup open","low arm short"):
        y[n]=REF
    elif fault=="buffer at zero rail code":
        y[n]=0
    elif fault=="high element short":
        y[n]=REF+(y[n]-REF)*K/(1+5*2e6/LOW)
    elif fault=="low arm open":
        # Before clamp operation the input follows its high-side pickup.
        y[n]=REF+K*np.clip(y[n]-REF,-1.2,1.2)
    elif fault=="lane frozen at cold":
        y[:]=0
    return y


def readiness(events):
    # Input flags represent independent observations. Timing-only model for
    # qualification before the reserve pulse. No assertion of actuator behavior.
    last=(None,None)
    residual_start=primary_start=None
    for frame,(t,seq,valid,quiet,primary) in enumerate(events):
        uninterrupted = frame==0 or abs(t-last_t-STEP)<1e-8
        fresh=uninterrupted and all(old is None or new==old+1 for old,new in zip(last,seq))
        if primary and uninterrupted:
            if primary_start is None:primary_start=t
        else:primary_start=None
        if quiet and all(valid) and fresh:
            if residual_start is None:residual_start=t
        else:residual_start=None
        allowed=bool(residual_start is not None and primary_start is not None and
                     t-residual_start>=.050-1e-10 and t-primary_start>=.060-1e-10)
        yield t,allowed
        last_t,last=t,seq


def restart(events):
    first=None
    revoked=[]
    previous=False
    for t,allowed in readiness(events):
        if allowed and first is None:first=t
        if previous and not allowed:revoked.append(t)
        previous=allowed
    return dict(first_ready_s=first,revoked_s=revoked,ready_at_end=previous)


def sequences():
    results=[]
    for mode in ("cold","hot until 90 ms","primary AC until 90 ms","mirror 1 open","mirror 2 open",
                 "lane A frozen","lane B frozen","CRC failure","reference failure","monitor power loss",
                 "late high pulse","late mirror loss","samples stop"):
        samples=[]
        for tick in range(641):
            t=tick*STEP
            event=tick==400
            ids=[tick,tick];valid=[True,True];quiet=True;primary=True
            if mode=="hot until 90 ms":quiet=tick>=360
            if mode=="primary AC until 90 ms":primary=tick>=360
            if mode.startswith("mirror "):primary=False
            if mode.startswith("lane "):ids[0 if mode=="lane A frozen" else 1]=0
            if mode in ("CRC failure","reference failure","monitor power loss"):valid[1]=False
            if mode=="late high pulse" and event:quiet=False
            if mode=="late mirror loss" and event:primary=False
            if mode=="samples stop" and tick>=400:
                # Independent deadline supplies the invalid observation. Without
                # a separately running deadline no software calls would arrive.
                valid=[False,False];ids=[399,399]
            samples.append((t,ids,valid,quiet,primary))
        result=restart(samples)
        expected={"cold":(.060,True),"hot until 90 ms":(.140,True),"primary AC until 90 ms":(.150,True),
                  "late high pulse":(.060,True),"late mirror loss":(.060,False),"samples stop":(.060,False)}.get(mode,(None,False))
        first=result["first_ready_s"]
        assert (first is None if expected[0] is None else abs(first-expected[0])<1e-8) and result["ready_at_end"]==expected[1],(mode,result)
        if mode.startswith("late ") or mode=="samples stop":assert result["revoked_s"]==[.1]
        results.append(dict(event=mode,**result))
    return results


def main():
    parent=SIM/"independent-bias-residual.json"
    loaded=json.loads(parent.read_bytes())
    endpoints=list(corners())
    bounds={str(v):[min(rail_from_indication(v,c) for c in endpoints),max(rail_from_indication(v,c) for c in endpoints)] for v in (-4.,4.)}
    error=max(abs(x-float(v)) for v,xs in bounds.items() for x in xs)
    assert error < 1.0
    # Each transfer is affine. Over each box of signed component error the
    # extrema of the inverse occur at endpoints. Upper-section error is <=2e.
    highcorners=[adc_for_rail(v,c) for v,c in product((-550.,550.),endpoints)]
    assert max(map(abs,highcorners))<1.2
    cases={"cold":[0,0,0,0],"warm bank":[60,30,0,0],"midpoint charge":[0,12,0,0],
           "screen bank charge":[0,0,60,0],"regulated screen charge":[0,0,0,60],
           "upper capacitor only":[3.8,-1.5,0,0]}
    faults=("pickup open","low arm short","buffer at zero rail code","high element short","low arm open","lane frozen at cold")
    rows=[]
    for name,v in cases.items():
        for n,f,lane in product(range(4),faults,range(2)):
            if f=="lane frozen at cold" and n!=0:
                continue
            bad=apply_fault(v,n,f);single=low(bad)
            rows.append(dict(state=name,node="whole lane" if f=="lane frozen at cold" else NODES[n],fault=f,affected_lane="AB"[lane],one_faulty_lane_low=single,
                             both_lanes_low=single and low(v)))
    assert all(not r["both_lanes_low"] for r in rows if r["state"]!="cold")
    common=[]
    for name,n in (("midpoint charge",1),("screen bank charge",2),("regulated screen charge",3)):
        shared=apply_fault(cases[name],n,"pickup open")
        common.append(dict(state=name,shared_node=NODES[n],both_lanes_low=low(shared)))
    assert all(r["both_lanes_low"] for r in common)
    passive=[]
    for row in loaded["passive"]:
        v=[4.,row["midpoint_at_4V_V"],4.,4.]
        passive.append(dict(start_V=row["start_bank_V"],cap_factor=row["capacitor_factor"],bleeders=row["bleeders"],
                            upper_V=v[0]-v[1],lower_V=v[1],bank_only_low=True,dual_signed_low=low(v)))
    warm=[]
    for row in loaded["warm"]:
        t=row["trace"]; warm.append(dict(mains_V=row["mains_V"],main_end_V=t["main_V"][-1],
                    raw_screen_end_V=t["raw_screen_V"][-1],denied_by_observed_bank=abs(t["main_V"][-1])>4.))
    assert sum(r["dual_signed_low"] for r in passive)==4 and all(r["denied_by_observed_bank"] for r in warm)
    dissipation=[]
    for elements in (6,5):
        rs=2e6*(1+RTOL); current=(550-(REF-RERR))/(rs+(elements-1)*2e6*(1-RTOL)+LOW*(1-RTOL))
        dissipation.append(dict(intact_high_elements=elements,peak_element_V=current*rs,peak_element_W=current**2*rs))
    budget_file=SIM.parent/"aux-supply/results/prebias-source-load.json"
    budget=json.loads(budget_file.read_bytes())
    raw_min=min(r["positive_V"][0] for r in budget["rows"] if r["route"]=="control 24 V")
    max_input_A=budget["allocations_A"]["local_readout"]
    parts_mA={"ADS131M08 analog and digital":7.7+.9,"ADS131M06 analog and digital":5.9+.7,
              "five bias buffers":5*1.5,"eight residual buffers":8*.028,
              "reference, supervisors, clock and interface allowance":5.}
    out_W=sum(parts_mA.values())*.001*3.3
    idle_A=.0004
    trial_eff=.75
    input_A=out_W/(trial_eff*raw_min)+idle_A
    required_eff=out_W/((max_input_A-idle_A)*raw_min)
    assert input_A < max_input_A and sum(parts_mA.values())*.001 > max_input_A
    sources={"resistors":"https://www.vishay.com/docs/28881/tnpve3.pdf",
             "residual buffers":"https://www.ti.com/lit/ds/symlink/opa333.pdf",
             "bias buffers":"https://www.ti.com/lit/ds/symlink/opa4392.pdf",
             "eight channels":"https://www.ti.com/lit/ds/symlink/ads131m08.pdf",
             "six channels":"https://www.ti.com/lit/ds/symlink/ads131m06.pdf"}
    record=dict(checkpoint="CB-440",hardware_verified=False,nodes=NODES,chips=["ADS131M08","ADS131M06"],ratio=K,
                budgets=dict(ratio_arm_fraction=RTOL,adc_gain_fraction=GTOL,reference_V=RERR,offset_and_noise_V=VERR,assembled_leakage_A=LEAK),
                manufacturer_sources=sources,power=dict(parts_mA=parts_mA,raw_min_V=raw_min,output_W=out_W,trial_efficiency=trial_eff,
                    input_A=input_A,available_input_A=max_input_A,allocated_idle_A=idle_A,minimum_efficiency=required_eff),
                component_corners=len(endpoints),inverted_endpoint_ranges=bounds,max_low_error_V=error,
                max_accepted_upper_magnitude_V=3+2*error,adc_extrema_V=[min(highcorners),max(highcorners)],
                element_stress=dissipation,post_discharge=passive,warm=warm,sensor_faults=rows,
                common_pickup_controls=common,sequences=sequences(),
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),parent,budget_file,SIM/"bias-reserve-start.json",
                       Path(__file__).with_name("check_primary_start_proof.py"))},
                scope="Analog corner bounds and logical single-fault comparisons. Restart window is an illustrative 5 V electrode-supply trial. Health flags, independent sampling, primary mirrors, absence-of-AC indication and deadline are input contracts. Common return loss, endpoint wiring, hardware veto, downstream socket voltage and service discharge require physical evidence.")
    (SIM/"residual-monitor.json").write_text(json.dumps(record,indent=1,allow_nan=False)+"\n")
    print(bounds,error,record["max_accepted_upper_magnitude_V"],record["adc_extrema_V"])
    print(len(rows),"fault cases",sum(r["one_faulty_lane_low"] for r in rows if r["state"]!="cold"),"single-lane false lows")
    print(dissipation)


if __name__=="__main__":
    main()
