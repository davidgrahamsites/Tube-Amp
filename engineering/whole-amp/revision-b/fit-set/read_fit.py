"""Compare one frozen return assembly at three tones against its exact earlier selection."""
from pathlib import Path
import sys
from math import isclose
import run_set as job
from run_set import m,read,sha,rm
from fit_model import E,R
import carrier_record as current

EARLY=R/"evidence/fixed-audio.json"
BASE=R/"evidence/choke-fitted.json"
TONES=tuple(sorted(m.TONES))
assert TONES==(20,1000,20000)


def reference():
    original,prior=read(BASE),read(EARLY)
    assert prior["source"]==sha(BASE)
    assert all(sha(R/"signal"/k)==v for k,v in prior["inputs"].items())
    assert [v["request"]for v in original["cases"]]==list(m.bank.BASE)
    assert len(original["cases"])==len(prior["rows"])==54
    assert not any(doc["release"] or doc["hardware_verified"]for doc in (original,prior))
    for item,source in zip(prior["rows"],original["cases"],strict=True):
        assert item["original"]==source["case"] and item["selected_Hz"]==source["request"]["hz"]
        assert item["circuit"]==source["fit"]["final"]
    return prior


def power(row):
    q,f,t=row["request"],row["fit"],row["result"]
    label=f'g{row["member"]:02}-{q["hz"]}'
    level=t["minimum"]
    assert level==t["maximum"] and t["levels"]==[level] and level["cycle"]==18
    assert t["checked_cycles"]==1 and tuple(t["limits_V"])==tuple(rm.LIMITS[str(q["hz"])])
    lo,hi=t["limits_V"]
    v=level["peak_V"]
    assert level["margin_V"]==min(v-lo,hi-v)
    pair=t["loads"]
    terms=current.load_case(dict(cycles=pair,case=label,margin_V=level["margin_V"]))
    for x in pair:
        loss=x["losses_W"]
        amps=x["rms_A"]
        r=q["copper"]
        for name,key in (("positive","P"),("negative","N")):
            for tag,ohm in (("switch",q["switch_ohm"]),("choke",q["choke_ohm"]),("board",r["actual_before_ohm"])):
                assert abs(loss[tag+"_"+key]-amps[name]**2*ohm)<1.e-10
        for coil in ("low","high"):
            wire=q[coil]*(1+.00393*q["rise_K"])
            assert isclose(wire,f["winding"]["R"+coil+"copper"],abs_tol=1.e-9)
            assert abs(loss[coil]-amps[coil]**2*wire)<1.e-10
        assert abs(loss["board_pair"]-amps["low"]**2*r["actual_pair_ohm"])<1.e-10
    def peak(*names):return max(sum(c["losses_W"][k]for k in names)for c in pair)
    return dict(**terms,voltage_Vpk=v,lower_V=v-lo,upper_V=hi-v,trim_ohm=f["trim_ohm"],
         choke_pair_W=peak("choke_P","choke_N"),coil_W=peak("low","high"),switch_pair_W=peak("switch_P","switch_N"),
         copper_W=peak("board_P","board_N","board_pair"),final_cycle_change_V=level["increment_V"],
         input_Vpk=level["input_V"],harmonic_pct=level["harmonic_pct"])


def group(folder,prior,index,selection_only=False):
    original=m.bank.BASE[index-1]
    earlier=prior["rows"][index-1]
    tag=original["hz"]
    tests=(tag,)if selection_only else TONES
    record=None
    shots=[]
    for hz in tests:
        path=folder/"grade-set"/f"g{index:02}-{hz}.json"
        row=read(path)
        q=row["request"]
        fit=row["fit"]
        assert not row["hardware_verified"] and not row["release"]
        assert row["member"]==index and row["source"]==job.STAMP and row["selected_hz"]==tag
        assert all(q[k]==original[k] for k in ("pf","low","high","side","part","L_uH","C_nF",
            "rise_K","switch_ohm","choke_ohm","room_switch_ohm","cal_choke_ohm"))
        assert q["hz"]==hz and q["steps"]==m.TONES[hz] and q["grade"]=="three"
        assert q["R4_ohm"]==5100 and q["R910_R911_ohm"]==[22000,24000] and q["feedback_ohm"]==46000
        assert q["Cf_pF"]==1200 and q["Cg_pF"]==(784. if (q["pf"],q["low"])==(1000,.7) else original["Cg_pF"])
        assert abs(fit["initial_Vrms"]-rm.TARGET)<1.e-6 and 110.6<fit["trim_ohm"]<4359.4
        assert (row["active"]==fit["transient"])==(hz==tag)
        frozen=dict(q,hz=tag,steps=m.TONES[tag])
        if record is None:record=dict(fit=fit,frozen=frozen,member=index,anchor=tag,original=earlier["original"])
        assert fit==record["fit"] and frozen==record["frozen"]
        old,=[x["values"] for x in earlier["measurements"]if x["hz"]==hz]
        result=power(row)
        delta={k:result[k]-old[k] for k in ("voltage_Vpk","margin_V","demand_W","filter_A","rms_leg_A","coil_W")}
        shots.append(dict(hz=hz,selected=hz==tag,fixture=row["active"],file=sha(path),
            result=result,delta=delta,loads=row["result"]["loads"]))
    assert len(set(z["fixture"]for z in shots))==len(tests)
    return dict(**record,shots=shots)
