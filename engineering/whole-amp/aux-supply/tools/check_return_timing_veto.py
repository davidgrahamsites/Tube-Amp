"""CB-433. Test the independent 3.3 V sense and the four-flag mute interface."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import sys
import subprocess

from tempfile import NamedTemporaryFile, gettempdir

from check_return_local_loss import compare
from held_return_models import LIBRARIES, MODULE

RESULTS = MODULE / "results"
AMP = MODULE.parent
sys.path.insert(0, str(AMP / "tools"))
from check_return_timer_startup import evaluate

RAIL = (3.3 * .985, 3.3 * 1.015)
TOP = 487000.
BOTTOM = {"rail":301000., "flags":750000.}
TOL = .001
SENSE_A = 15e-9
PULLDOWN = 330e3


def divider(top, bottom):
    rows = []
    for rt, rb, leak, ref in product((1-TOL,1+TOL),(1-TOL,1+TOL),(-SENSE_A,SENSE_A),(.99,1.01)):
        upper, lower = rt*top, rb*bottom
        rows.append(dict(rising_V=1.194*ref*(1+upper/lower)+leak*upper,
                         falling_V=1.188*ref*(1+upper/lower)+leak*upper))
    return dict(min_fall_V=min(x["falling_V"] for x in rows),
                max_rise_V=max(x["rising_V"] for x in rows), corners=rows)


def electrical():
    high, low = RAIL[1], RAIL[0]
    sense = {name:divider(TOP,r) for name,r in BOTTOM.items()}
    earlier=json.loads((RESULTS/"return-clock-power.json").read_text())["budget"]
    # 3.3 V status is static in play. Bound six IC/static load terms together.
    load = dict(four_input_pulldowns_A=4*high/(PULLDOWN*.99), four_input_leaks_A=4e-6,
                logic_Icc_A=2e-6, rail_divider_A=high/((TOP+BOTTOM["rail"])*(1-TOL))+SENSE_A,
                status_divider_A=high/((TOP+BOTTOM["flags"])*(1-TOL))+SENSE_A)
    allocated=earlier["allocations"]["other_static_load_A"]
    open_v = 1e-6*PULLDOWN*1.01
    limits = dict(input_open_max_V=open_v, open_margin_V=.2*low-open_v,
                  driven_high_margin_V=min(v-.30-.7*v for v in RAIL),
                  driven_low_margin_V=.2*low-.30, rail_release_margin_V=low-sense["rail"]["max_rise_V"],
                  rail_trip_margin_to_3V_V=sense["rail"]["min_fall_V"]-3,
                  good_release_margin_V=low-.1-sense["flags"]["max_rise_V"],
                  bad_trip_margin_V=sense["flags"]["min_fall_V"]-.1,
                  new_static_A=sum(load.values()), remaining_static_A=allocated-sum(load.values()),
                  new_held_A=6.5e-6+2*.25e-6, held_allowance_A=earlier["held_interface_allowance_A"])
    assert min(limits[k] for k in limits if 'margin' in k)>0 and limits['remaining_static_A']>0
    assert limits['new_held_A'] < limits['held_allowance_A']
    # Each incoming divider must pass through its upper resistor. Deliberately
    # assign all incoming current to the dead rail, ignoring divider shunts.
    reverse_A=2*high/(TOP*(1-TOL))
    old_bleed=(30704+10000)*(1+TOL)
    ghosts=dict(timing_live_held_dead_max_added_A=reverse_A,
                existing_held_bleed_max_ohm=old_bleed,
                max_held_V_from_these_inputs_only=reverse_A*old_bleed,
                held_live_timing_dead_model_injection_A=2*SENSE_A,
                max_timing_V_from_two_bias_currents=2*SENSE_A*(TOP+BOTTOM["rail"])*(1+TOL))
    states=[]
    for flags in product((0,1),repeat=4):
        for timing in (0.,2.7,*RAIL):
            expected=timing in RAIL and all(flags)
            if timing in RAIL:
                pin_V=[timing-.30 if value else .30 for value in flags]
                assert all(v>.7*timing or v<.2*timing for v in pin_V)
                # Use the worst valid AND output in the direction being tested.
                aggregate=timing-.10 if min(pin_V)>.7*timing else .10
            else:
                # Inject a stuck-high aggregate on a dead or browned-out rail.
                aggregate=RAIL[1]
            channel_high=(timing>sense["rail"]["max_rise_V"],
                          aggregate>sense["flags"]["max_rise_V"])
            channel_low=(timing<sense["rail"]["min_fall_V"],
                         aggregate<sense["flags"]["min_fall_V"])
            assert all(channel_high) if expected else any(channel_low)
            states.append(dict(flags=flags,timing_V=timing,aggregate_V=aggregate,
                               channel_high=channel_high,channel_low=channel_low,
                               permit=all(channel_high)))
    # A source open at the protected input pad discharges through its pulldown.
    opens=[]
    for cap in (5,15,50):
        decay=PULLDOWN*1.01*cap*1e-12*math.log((high-open_v)/(.2*low-open_v))
        opens.append(dict(pin_pF=cap, maximum_to_low_us=decay*1e6))
    return dict(dividers=sense, loads=load, levels=limits, reverse=ghosts, states=states,
                input_open=opens, fall_to_logic_floor_us=(sense["rail"]["min_fall_V"]-3)/.002)


def replay(job, model):
    fault, cap_pf, max_us = job
    # Comparator macromodel and native permission net. Drive the external
    # aggregate output explicitly. Flags stay high in the separate rail tests.
    ramp = {"status": .01, "rail_step": .10, "rail_decay": 1650., "status_open": .01, "control": .10}[fault]
    def source(node, interrupted):
        if not interrupted:
            return f"V{node} {node} 0 3.3"
        return (f"V{node} {node} 0 PWL(0 3.3 2m 3.3 {2000+ramp}u 0 "
                "4m 0 4.0001m 3.3)")
    lines=[f"3.3 V timing protection {fault}",f'.lib "{model}"',
           source("rail",fault in ("rail_step","rail_decay","control")), source("good",fault=="status"),
           "Vhold held 0 5",f"Ra {'good' if fault=='control' else 'rail'} sa {TOP}",f"Rab sa 0 {BOTTOM['rail']}",
           f"Rb {'contact_out' if fault=='status_open' else 'good'} sb {TOP}",f"Rbb sb 0 {BOTTOM['flags']}",
           f"Ca sa 0 {cap_pf}p",f"Cb sb 0 {cap_pf}p",
           "Xd sa sb ok ok held 0 TPS3780A_TRANS","Rp held ok 39k","Cwire ok 0 110p",
           f".tran 0 4.3m 0 {max_us}u"]
    if fault=="status_open":
        lines.extend(["Vcontact contact 0 PWL(0 1 2m 1 2.00001m 0 4m 0 4.0001m 1)",
                      "Sflag good contact_out contact 0 connection",
                      ".model connection SW(Ron=1 Roff=1e12 Vt=.5 Vh=0)"])
    pin="sb" if fault in ("status","status_open") else "sa"
    name="good" if fault=="status" else "rail"
    # Time at the ideal instant DC divider would trip; compare it with the
    # actual sense-pin crossing and permission falling through a valid LOW.
    threshold=1.188*(1+TOP/BOTTOM["flags" if fault=="status" else "rail"])
    vals={"before":"FIND V(ok) AT=1.99m","fault":"FIND V(ok) AT=3.99m","after":"FIND V(ok) AT=4.29m",
          "source_trip":f"WHEN V({name})={threshold} FALL=1 TD=1.99m",
          "sense_trip":f"WHEN V({pin})=1.188 FALL=1 TD=1.99m",
          "clear":"WHEN V(ok)=1.5 FALL=1 TD=1.99m","restored":"WHEN V(ok)=3.5 RISE=1 TD=3.99m",
          "rail_at_clear":"FIND V(rail) WHEN V(ok)=1.5 FALL=1 TD=1.99m"}
    if fault=="status_open":
        vals["source_trip"]="WHEN V(contact)=0.5 FALL=1 TD=1.99m"
    if fault=="control":
        vals={"permission_min":"MIN V(ok) FROM=1.99m TO=3.99m","timing":"FIND V(rail) AT=3m"}
    deck="\n".join(lines+[f".meas TRAN {k} {v}" for k,v in vals.items()])
    runner=Path(__file__).with_name("replay_return_timing_veto.py")
    fingerprint=sha256(model.read_bytes()+deck.encode()+runner.read_bytes()+Path(__file__).read_bytes()).hexdigest()
    folder=Path(gettempdir())/"renegade-cb433-native"
    folder.mkdir(exist_ok=True)
    target=folder/(fingerprint+".json")
    if target.is_file():
        result=json.loads(target.read_text())
    else:
        attempts=[]
        options=("method=trap reltol=1e-3 trtol=7", "method=gear reltol=1e-3 abstol=1e-10 vntol=1e-5 trtol=7",
                 "method=trap reltol=5e-4 trtol=3","method=gear reltol=2e-3 trtol=7")
        result={}
        for opt in options:
            cfg=dict(deck=deck, fault=fault, max_us=max_us, options=opt,
                     threshold=.5 if fault=="status_open" else threshold)
            try:
                proc=subprocess.run([sys.executable,str(runner)],input=json.dumps(cfg),
                                    capture_output=True,text=True,timeout=45)
            except subprocess.TimeoutExpired:
                attempts.append(dict(options=opt,diagnostic="45 s solver timeout"))
                continue
            if proc.returncode:
                attempts.append(dict(options=opt,diagnostic=proc.stderr[-250:]))
                continue
            result=json.loads(proc.stdout)
            if result["complete"]:
                result["options"]=opt
                break
            attempts.append(dict(options=opt,**result))
        result["attempts"]=attempts
        if not result.get("complete"):
            return dict(fault=fault,sense_pF=cap_pf,max_step_us=max_us,complete=False,
                        diagnostics=attempts,deck_sha256=sha256(deck.encode()).hexdigest())
        with NamedTemporaryFile(mode="w",dir=folder,delete=False) as tmp:
            json.dump(result,tmp,allow_nan=False)
        Path(tmp.name).replace(target)
    m=result["measures"]
    if fault=="control":
        assert m["permission_min"]>4.7 and m["timing"]<.01
        return dict(measures=m,deck_sha256=sha256(deck.encode()).hexdigest())
    assert m["before"]>4.7 and m["fault"]<.30 and m["after"]>4.7
    assert m["sense_trip"]>=m["source_trip"]-max_us*1e-6 and m["clear"]>m["sense_trip"]
    d=(m["clear"]-m["source_trip"])*1e6
    return dict(fault=fault,sense_pF=cap_pf,max_step_us=max_us,complete=True,solver=result,measures=m,delay_from_source_us=d,
                delay_from_flag_edge_us=(m["clear"]-.002)*1e6 if fault=="status" else None,
                deck_sha256=sha256(deck.encode()).hexdigest())


def latch_trace(row):
    # CB-401 starts the bridge timer healthy. Feed it the shared permission
    # crossings from this fixture, keeping other fault inputs deasserted.
    m=row["measures"]
    lost,back=m["clear"]*1e9,m["restored"]*1e9
    events=[(0,"off",{},False),(100000,"bridge timer ready",{"ready":True},False),
            (1000000,"initial permission",{"power_good":True},False),
            (1200000,"operate ARM",{"arm":True},True),(1300000,"release ARM",{"arm":False},True),
            (lost,"timing veto",{"power_good":False},False),
            (lost+1000,"hold ARM during fault",{"arm":True},False),
            (back,"power returns",{"power_good":True},False),(back+10000,"release ARM",{"arm":False},False),
            (back+20000,"fresh ARM",{"arm":True},True)]
    trace=evaluate(events,1769.8)
    assert all(t["RUN"]==t["expected_RUN"] for t in trace)
    return trace


def main(model):
    assert sha256(model.read_bytes()).hexdigest()==LIBRARIES["TPS3780A"][0]
    dc=electrical()
    cases=list(product(("status","status_open","rail_step","rail_decay"),(5,15,50),(.2,.1)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(lambda job:replay(job,model),cases))
    counterexample=replay(("control",15,.1),model)
    # Local 100 nF bypass with ±20% installed tolerance. Keep the full
    # previous 50 µA allowance on the held side at both load extremes.
    hold_jobs=list(product(("raw only","unheld only","common fast","common slow","pass open"),
                           (.00705,.00905),(4.925,5.075),(54.48e-6,81.72e-6)))
    with ProcessPoolExecutor(max_workers=4) as pool:
        fs=[pool.submit(compare,j,storage=15e-6) for j in hold_jobs]
        held=[f.result() for f in fs]
    assert all(r["passed"] for r in held)
    timing=json.loads((RESULTS/"return-retimed-echo.json").read_text())["trial"]
    worst=max(r["width_us"] for r in timing["rows"])
    remaining=100-(.35+3*worst)
    controls=[]
    for fault,cap in product(("status","status_open","rail_step","rail_decay"),(5,15,50)):
        a,b=[r for r in rows if r["fault"]==fault and r["sense_pF"]==cap]
        if not a["complete"] or not b["complete"]:
            continue
        assert abs(a["delay_from_source_us"]-b["delay_from_source_us"]) < .25
        controls.append(dict(fault=fault,sense_pF=cap,step_spread_us=abs(a["delay_from_source_us"]-b["delay_from_source_us"]),
                             latch=latch_trace(b)))
    budget=[dict(sense_pF=r["sense_pF"], downstream_us=r["delay_from_flag_edge_us"],
                 left_for_detector_and_logic_us=remaining-r["delay_from_flag_edge_us"])
            for r in rows if r["complete"] and r["fault"]=="status" and r["max_step_us"]==.1]
    rc=[]
    for pf in (5,15,50):
        top,bot=TOP,BOTTOM["flags"]
        rest=3.3*bot/(top+bot)
        for action,rth in (("driven low",top*bot/(top+bot)),("wire open",bot)):
            delay=rth*pf*1e-12*math.log(rest/1.188)
            rc.append(dict(action=action,sense_pF=pf,source_to_sense_us=delay*1e6,
                           remaining_before_detector_us=remaining-delay*1e6))
    out=dict(checkpoint="CB-433",hardware_verified=False,parts=["Nexperia 74HCS21","TI TPS3780A"],
             sources=["https://assets.nexperia.com/documents/data-sheet/74HCS21.pdf",
                      "https://www.ti.com/lit/ds/symlink/tps3780.pdf","https://www.ti.com/lit/zip/sbvm491",
                      "https://www.ti.com/lit/ds/symlink/iso7041.pdf",
                      "https://www.analog.com/media/en/technical-documentation/data-sheets/LTC6993-6993-1-6993-2-6993-3-6993-4.pdf"],
             sources_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                             (model,Path(__file__),Path(__file__).with_name("replay_return_timing_veto.py"),AMP/"tools/check_return_timer_startup.py",RESULTS/"return-clock-power.json",
                              RESULTS/"return-retimed-echo.json",RESULTS/"return-local-loss.json")},
             dc=dc, replays=rows,controls=controls,passive_discharge=rc, incorrect_rail_connection=counterexample, held_bypass_replays=held, two_extra_edges_remaining_us=remaining,
             remaining_after_interface=budget,
             scope="Separate direct timing-rail sense and all-four-status sense. Driven transitions from a nominal 3.3 V external source, 5 V held, 110 pF permission bus. Comparator simulation nominal, prior latch behavioral. Reverse injection is a resistor bound and powered pin-bias estimate, not a macromodel leakage measurement. No full startup, actual channel overdrive/delay, capacitance, backfeed or gate measurement.")
    (RESULTS/"return-timing-veto.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(dc["levels"],dc["reverse"],budget,flush=True)


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("model",type=Path)
    main(cli.parse_args().model)
