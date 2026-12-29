"""Prepare an offline, fixed-setting comparison. All numbers come from the checked transient records."""
from pathlib import Path
import json,sys
from read_fit import read,sha,E,R,rm,reference
import compare_set as calc
from allowance import TERMS,draw

DATA=E/"replay.js"
EARLY=R/"evidence/choke-fitted.json"


def pack(doc):
    assert doc["inputs"]==calc.inputs() and not any(doc[k]for k in ("hardware_verified","operation_authorized","release"))
    original=read(EARLY)["cases"]
    prior=reference()["rows"]
    rows=[]
    for item in doc["assemblies"]:
        ix=item["member"]
        q=item["frozen"]
        old=original[ix-1]
        control=prior[ix-1]
        assert item["original"]==control["original"]==old["case"]
        shots=[]
        for point in sorted(item["shots"],key=lambda x:x["hz"]):
            hz=point["hz"]
            r=point["result"]
            before,=[v["values"] for v in control["measurements"]if v["hz"]==hz]
            sample=dict(hz=hz,peak=r["voltage_Vpk"],prior=before["voltage_Vpk"],
                head=r["margin_V"],previous=before["margin_V"],filter=r["filter_A"],
                power=r["demand_W"],oldPower=before["demand_W"],oldFilter=before["filter_A"],
                coil=r["coil_W"],switch=r["switch_pair_W"],copper=r["copper_W"],choke=r["choke_pair_W"],
                current=r["rms_leg_A"],test=r["name"])
            lo,hi=rm.LIMITS[str(hz)]
            for a,b in (("peak","head"),("prior","previous")):
                assert abs(min(sample[a]-lo,hi-sample[a])-sample[b])<1.e-10
            shots.append(sample)
        rows.append(dict(id=ix,hz=item["anchor"],pf=q["pf"],low=q["low"],high=q["high"],side=q["side"],
            trim=item["fit"]["trim_ohm"],oldTrim=old["fit"]["trim_ohm"],cg=q["Cg_pF"],oldCg=old["request"]["Cg_pF"],shots=shots))
    group=doc["all"]
    modes=group["budget"]["scenarios"]
    for y in modes:
        for key in TERMS:
            amps=[y["pvcc_A"]+y["analog_and_protection_A"]+point["filter"]+
                (point["power"]+y["unmodeled_W"])/y["rail_V"]+y["adjustments_A"][key]
                for row in rows for point in row["shots"]]
            assert abs(max(amps)-y["peak"]["A"]-y["adjustments_A"][key])<1.e-11
            assert {k:sum(n<=v for n in amps)for k,v in group["limits_A"].items()}==y["under"][key]
    return dict(rows=rows,modes=modes,limits=group["limits_A"],bands=rm.LIMITS,terms=TERMS,source=doc["inputs"],
        aggregate={k:doc[k]["summary"] for k in ("all","right_off","right_on")},selection_only=doc["selection_only"],
        release=False,hardware_verified=False,operation_authorized=False,code=sha(Path(__file__)))


def make(path):
    data=pack(read(path))
    assert not data["selection_only"] and len(data["rows"])==54 and all(len(r["shots"])==3 for r in data["rows"])
    return "window.FIT_REPLAY="+json.dumps(dict(data,receipt=sha(path)),separators=(",",":"),allow_nan=False)+";\n"


if __name__=="__main__":
    assert __debug__
    if "--selection"in sys.argv:
        print("grade_view.py selected",len(pack(read(calc.SELECT))["rows"]))
    else:
        content=make(calc.OUT)
        if "--check"not in sys.argv:DATA.write_text(content)
        assert DATA.read_text()==content
        print("grade_view.py",len(content),sha(DATA),flush=True)
