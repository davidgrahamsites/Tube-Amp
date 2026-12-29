"""Build or verify the local read-only T05-G comparison receipts."""
import argparse
import csv
import io
import json
from math import isclose
from pathlib import Path

import alternatives
import hold
import inputs
import led_cases
import limits
import supply

DEST=Path(__file__).resolve().parent/"evidence"


def csv_data(items):
    stream=io.StringIO()
    out=csv.DictWriter(stream,list(items[0]),lineterminator="\n")
    out.writeheader()
    for row in items:
        out.writerow({k:f"{v:.11g}" if isinstance(v,float) else v for k,v in row.items()})
    return stream.getvalue()


def describe(rows,x,dual):
    selected=[r for r in rows if r["copies"]==1+dual]
    finite=[r for r in selected if r["rise_ms"]>0]
    maximum={k:max(r[k] for r in selected if r[k] is not None) for k in
        ("VP_full_ms","VA_input_peak_mA","VA_start_peak_each_mW","VP_input_peak_mA",
         "J2_peak_mA","J2_ex_C30_peak_mA","J2_aligned_mA","J2_uncommanded_mA","U5_cap_energy_mJ",
         "U5_peak_cap_W","U5_screen_W","U5_cap_average_W","eligible_75_ms")}
    budget=x["steady"]["base_mA"]+39
    count={k:sum(r[k]>budget for r in finite) for k in ("J2_peak_mA","J2_aligned_mA","J2_uncommanded_mA")}
    stall={k:sum(r[k] is None for r in selected) for k in ("V3_60_ms","V3_75_ms","V3_full_ms")}
    return dict(cases=len(selected),finite=len(finite),maxima=maximum,above_budget=count,
          no_solution=stall,low_transfer=supply.receiver(x),
          example=supply.cold(x,15.,.010,"late",1.,2.,0.,1+dual),
          X7R_high_sensitivity=supply.cold(x,15.75,5.,"late",1.265,1.15,.25,1+dual),
          fast_raw_edge=supply.cold(x,15.75,.0001,"peak",.5,3.66,0.,1+dual),
          implicit_temperature_C={str(r):85+maximum["U5_screen_W"]*r for r in [41.7,74.5]},
          steady_JA_required_85_C_W=(125-85)/maximum["U5_screen_W"])


def deck():
    x=inputs.get()
    packages,e96,drift=alternatives.selections(x)
    nominal,wide=(led_cases.row("original",case,x["reserve"]["start_V"]) for case in ("new","failed"))
    change=led_cases.row("four","failed",x["reserve"]["start_V"])
    cold=supply.cold_rows(x)
    cases=led_cases.options(x)
    variations=[dict(led=item["option"],**row) for item in (wide,change) for row in hold.windows(x,item)]
    loads=[dict(led=item["option"],**row) for item in (nominal,change) for row in limits.current(x,item)]
    stopped=limits.stopped(x)
    def peak(item,hot):
        pool=[v for v in loads if v["led"]==item["option"] and v["hot_factor"]==hot and
              v["play_floor_met"] and not v["right_on"]]
        return max(pool,key=lambda v:v["V3_short_increment_mA"])
    keycases=[r for r in stopped if r["reverse_uA"]==322. and r["U2_uA"]==30. and r["bank_factor"]==1.]
    fast=hold.recovery(x)
    repeats=hold.repetitions(x,change)
    va=hold.va_repeat(x)
    reuse=hold.verify_prior(x)
    current=x["steady"]["peak_play"]["J2_mA"]+change["Imax_mA"]-nominal["Imax_mA"]
    assert isclose(current+limits.divider_increment(14.5),peak(change,1)["J2_mA"])
    summary=dict(hold=True,hardware_verified=False,release=False,operation_authorized=False,order=False,
        files=x["receipts"],alternatives=packages,budget_mA=x["steady"]["base_mA"]+39,source_steady=x["steady"]["peak_play"],
        archived_play_checks=x["steady"]["points"],archived_supply_points=x["source"]["cases"],
        supply_meets=x["source"]["passed"],replayed_windows=reuse,charge_crosschecks=limits.thermal(x),
        dividers=dict(single=supply.uvlo(),intermediate=limits.ovs(False),dual=limits.ovs()),
        cold=dict(single=describe(cold,x,False),dual=describe(cold,x,True)),C30=supply.raw_step(),
        VP_fixed_uA=x["reserve"]["fixed_stopped_uA"],active_leakage=keycases,
        stopped_samples=len(stopped),held_samples=len(variations),VA_hot=limits.va_hot(x),
        LED=dict(standard=nominal,failed=wide,proposed=change,faults=led_cases.faults(x)),
        static=[peak(i,h) for i in (nominal,change) for h in (1.,2.,5.)],
        control=limits.startup_pin(x),restart=dict(VP=len(repeats),VA=len(va),RCB=len(fast)))
    return summary,{"cold":cold,"led":cases,"loss":variations,"limits":loads,
                     "stopped":stopped,"refill":repeats,"analog":va,"reclose":fast,"e96":e96,"drift":drift}


def run(write):
    summary,tables=deck()
    files={name+".csv":csv_data(rows) for name,rows in tables.items()}
    files["summary.json"]=json.dumps(summary,allow_nan=False,indent=1,sort_keys=True)+"\n"
    for name,text in files.items():
        p=DEST/name
        if write:
            p.write_text(text)
        if p.read_text()!=text:
            raise ValueError(f"Recheck {name}")
    print("T05-G desk study", {k:len(v) for k,v in tables.items()})
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--write",action="store_true")
    if not __debug__:
        raise RuntimeError("Run the comparison without -O.")
    run(parser.parse_args().write)
