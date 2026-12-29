"""Compare 54 frozen-circuit choices with identical earlier endpoints and separate supply assumptions."""
from pathlib import Path
from collections import Counter
import sys,json
import read_fit as measure
import allowance as charge
import pin_contract
from read_fit import sha,read,E,R,TONES,job,BASE,EARLY
OUT=E/"response.json"
SELECT=E/"selection.json"


def subsets(rows,plan,off):
    checks=[(i,t)for i,t in enumerate(plan["budget"]["scenarios"])if t["right_enabled"]!=off]
    assert len(checks)==6
    def amount(t,v,term):
        return charge.draw(t,v)+t["adjustments_A"][term]
    totals={}
    for term in charge.TERMS:
        demand=[(amount(t,v,term),v["name"],i)for i,t in checks for v in rows]
        peak,name,idx=max(demand)
        count={}
        for k,limit in plan["limits_A"].items():
            count[k]=sum(a<=limit for a,_,_ in demand)
            assert count[k]==sum(t["under"][term][k]for _,t in checks)
        totals[term]=dict(within=count,peak_A=peak,test=name,mode=idx,
                   extra_A=peak-plan["limits_A"]["0"],reserve_A={k:v-peak for k,v in plan["limits_A"].items()})
    return dict(checks=len(rows)*6,summary=totals)


def inputs():
    return {str(p.relative_to(R)):sha(p)for p in [Path(__file__),BASE,EARLY,charge.CLAMP,
        *[Path(m.__file__)for m in (job,measure,charge,pin_contract)]]}


def study(folder,initial):
    stamp=inputs()
    earlier=measure.reference()
    items=[measure.group(folder,earlier,i,initial)for i in range(1,55)]
    assert len({x["fit"]["final"]for x in items})==54
    assert Counter(x["anchor"]for x in items)==Counter({t:18 for t in TONES})
    shots=[dict(s,anchor=a["anchor"],member=a["member"])for a in items for s in a["shots"]]
    total=len(shots)
    assert len({x["fixture"]for x in shots})==total==(54 if initial else 162)
    rows=[v["result"]for v in shots]
    levels=dict(earlier["aggregate"]["limits_A"])
    levels["25"]=levels["0"]+.025
    plan=charge.compare(rows,levels)
    off=subsets(rows,plan,True)
    on=subsets(rows,plan,False)
    for label,summary in plan["summary"].items():
        assert all(n==off["summary"][label]["within"][k]+on["summary"][label]["within"][k]for k,n in summary["within"].items())
    assert plan["budget"]["inputs"]==earlier["aggregate"]["budget"]["inputs"]
    def point(key,pr=max):
        row=pr(rows,key=lambda r:r[key])
        return dict(label=row["name"],value=row[key])
    keys=("peak_A","rms_leg_A","rms_low_A","rms_high_A","copper_W","filter_A","demand_W","coil_W",
        "switch_pair_W","choke_pair_W","error_W","cycle_change_W","harmonic_pct")
    edges={k:point(k)for k in keys}
    verdict=dict(passing=sum(x["margin_V"]>=0 for x in rows),minimum=point("margin_V",min),
                 lowest=point("voltage_Vpk",min),highest=point("voltage_Vpk"),peaks=edges)
    by={}
    for a in TONES:
        for b in TONES:
            group=[x for x in shots if (x["anchor"],x["hz"])==(a,b)]
            if initial and a!=b:assert not group;continue
            assert len(group)==18
            v=[r["result"]for r in group]
            raw=charge.compare(v,levels)
            by[f"{a}/{b}"]=dict(total=len(v),voltage_min_V=min(x["margin_V"] for x in v),
                 within=sum(x["margin_V"]>=0 for x in v),base=raw["summary"]["base"])
    diff={}
    for key in shots[0]["delta"]:
        nums=[q["delta"][key]for q in shots]
        diff[key]=dict(smaller=sum(v<0 for v in nums),larger=sum(v>0 for v in nums),
            minimum=min(nums),maximum=max(nums),min_test=rows[nums.index(min(nums))]["name"],
            max_test=rows[nums.index(max(nums))]["name"])
    assert inputs()==stamp
    return dict(selection_only=initial,inputs=stamp,models=job.STAMP,board_pins=pin_contract.both(),
          hardware_verified=False,release=False,operation_authorized=False,groups=by,
          total=total,voltage=verdict,delta=diff,all=plan,right_off=off,right_on=on,assemblies=items,
          scope="Frozen components after a single cold trim. The voltage decision uses the cycle 18 fundamental. "
             "Supply sensitivity uses the larger of two cycle means for each load term. "
             "It does not simulate switching ripple or alter U6. The right channel is strapped off on T05-B and T05-C.")


if __name__=="__main__":
    assert __debug__
    initial="--selection"in sys.argv
    name=SELECT if initial else OUT
    doc=study(Path(sys.argv[1]),initial)
    if "--check"not in sys.argv:name.write_text(json.dumps(doc,separators=(",",":"),allow_nan=False)+"\n")
    assert doc==read(name)
    print("compare_set.py",doc["total"],doc["voltage"]["passing"],doc["voltage"]["minimum"],flush=True)
    for key in ("all","right_off","right_on"):
        print(key,[(k,v["within"],round(v["extra_A"]*1000,6))for k,v in doc[key]["summary"].items()],flush=True)
