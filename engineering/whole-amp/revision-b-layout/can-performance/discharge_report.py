"""Keep matched load, layout, grid and source identities with the temperature differences."""
from pathlib import Path
from collections import Counter
from itertools import product
import sys,json
import numpy as np
import discharge_heat as trial
from discharge_heat import fit,E,L,read,sha,heat,study
WATCH=("C29","C30","R501","R502","R503","R546","R547","R548","R549","D510","D511","J1106","J1107","J1109","D3","D4","D5","D6")
PROJECT=L/"discharge-review/power/PowerControl_B.kicad_pcb"
REPORT=E/"heat.json"
CONFIG=[("target",2.),("target",1.),("shielded",1.),("target",.5),("shielded",.5)]


def change(a,b):
    return dict(before=a,after=b,delta=b-a)


def compare(base,selected):
    a,b=base["result"],selected["result"]
    assert set(a["land_C"])==set(b["land_C"]) and len(b["land_C"])==432
    assert abs(a["watts"]["device"]-b["watts"]["device"])<1.e-9
    pads={k:change(a["land_C"][k]["peak_C"],b["land_C"][k]["peak_C"]) for k in sorted(b["land_C"])}
    low=min(pads,key=lambda r:pads[r]["delta"])
    high=max(pads,key=lambda r:pads[r]["delta"])
    boards={}
    for key in ("power","main","reverb"):
        prev,next_=a["board"][key],b["board"][key]
        boards[key]=dict(peak_C=change(prev["peak_C"],next_["peak_C"]),
                local_mW=change(a["local_W"][key]*1.e3,b["local_W"][key]*1.e3),
                nearest=next_["hottest"][:3],layers=len(next_["layers"]),
                flow_to_rear_mW=[g["net_W"]*1.e3 for g in b["heat_flow"][key]["gap_to_next_foil"]])
        assert len(boards[key]["flow_to_rear_mW"])+1==boards[key]["layers"]
    return dict(boards=boards,pads_C={k:pads[k] for k in WATCH},min_ref=low,min_C=pads[low],
          max_ref=high,max_C=pads[high],max_residual_W=b["max_residual_W"],balance_W=b["conservation_error_W"],
          net_in_W=b["watts"]["net_in"],net_out_W=b["watts"]["net_out"],device_W=b["watts"]["device"],
          hottest_part={k:change(a["devices"][k]["body_C"],x["body_C"]) for k,x in b["devices"].items()if k!="C141"},
          junction_C={k:change(a["balance"]["junction_C"][k],v)for k,v in b["balance"]["junction_C"].items()})


def one(folder,mode,h,signal,state,active,signature):
    old,new=trial.locations(folder,mode,h,signal,state)
    data=read(new)
    before=read(old)
    assert data["inputs"]==signature and data["basis"]==sha(old)
    assert data["boards"]==dict(before["boards"],power=active["trial"])
    assert data["bridge_input"]==before["bridge_input"] and data["circuit"]==before["circuit"]
    for rec in (data,before):
        assert (rec["mode"],rec["step_mm"],rec["signal"],rec["state"])==(mode,h,signal,state)
        assert not any(rec[k]for k in ("release","hardware_verified","operation_authorized"))
    assert data["fields_hash"]==sha(new.with_suffix(".npz"))
    return dict(mode=mode,h=h,signal=signal,state=state,basis=sha(old),receipt=sha(new),
        field_hash=data["fields_hash"],bridge=data["bridge_input"],circuit=data["circuit"],
        **compare(before,data))


def identify():
    active=study.check()
    assert sha(PROJECT)==active["trial"]
    fit.proof()
    return active,trial.manifest()


def report(folder):
    active,signature=identify()
    receipt=read(E/"project.json")
    assert active["trial"]==receipt["board_hash"] and not receipt["release"]
    rows=[]
    for mode,h in CONFIG:
        group=[one(folder,mode,h,*item,active,signature) for item in trial.jobs(mode,h)]
        if h!=2:trial.selection.validate({r["signal"]:r for r in group if r["state"]=="nominal"},trial.selection.reference())
        rows.extend(group)
        print("discharge_report.py",mode,h,len(group),max(x["boards"]["power"]["peak_C"]["after"] for x in group),flush=True)
    assert len(rows)==len({r["receipt"] for r in rows})==107
    assert max(abs(x["balance_W"]) for x in rows)<1.e-6 and max(x["max_residual_W"]for x in rows)<1.e-8
    assert all(abs(x["net_in_W"]-x["net_out_W"])<1.e-6 for x in rows)
    assert (active,signature)==identify()
    return dict(rows=rows,before=active["source"],after=active["trial"],project=sha(E/"project.json"),
        code=sha(Path(__file__)),inputs=signature,hardware_verified=False,operation_authorized=False,release=False)


if __name__=="__main__":
    assert __debug__
    folder=Path(sys.argv[1])
    if "--one" in sys.argv:
        a,s=identify()
        r=one(folder,"target",.5,"187","nominal",a,s)
        print("discharge_report.py",r["max_ref"],r["min_ref"],r["pads_C"]["C30"])
    else:
        doc=report(folder)
        if "--check" not in sys.argv:REPORT.write_text(json.dumps(doc,allow_nan=False,indent=1)+"\n")
        assert read(REPORT)==doc
