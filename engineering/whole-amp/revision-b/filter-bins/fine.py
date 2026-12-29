"""Compare the saved 6.5 µH 20 kHz pairs. Only the report receipt is writable."""
import argparse
from pathlib import Path
import json
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
R = HERE.parent
sys.path.insert(0, str(R/"signal"))
import leg_review as rev
from leg_review import fit, v, read, sha, check

OUT = HERE/"fine.json"


def paired(first, fine):
    q, f = fine["request"], fine["fit"]
    assert first["request"] == dict(q,steps=1200) and first["fit"] == f
    assert (q["part"], q["hz"], q["steps"], q["Cf_pF"]) == ("744325650",20000,2400,1200)
    side = q["side"]
    assert q["rise_K"] == (60,0)[side] and q["switch_ohm"] == (.135,.09)[side]
    assert q["L_uH"] == (6.487,6.513)[side] and abs(q["C_nF"]-(679.32,680.68)[side])<1e-8
    assert (q["allowance"]["fixed"],q["allowance"]["pot"],q["allowance"]["divider"]) == (5760,5000,.0015)
    for key, rise in (("cal_choke_ohm",5),("choke_ohm",q["rise_K"]+5)):
        assert abs(q[key]-.0125*(1.1,.9)[side]*(1+.00393*rise))<1e-12
    for j, ref in enumerate((q["Cf_pF"],q["Cg_pF"]),5):
        for stage, drift in (("before",.0005),("after",.0023)):
            assert abs(abs(f["corner"][stage][j]*1e12/ref-1)-drift)<1e-10
    a, b = check(first), check(fine)
    assert all(c["intervals"]>=r["request"]["steps"]-1 for r in (first,fine) for c in r["cycles"])
    rg, rf = f["final_leg_ohm"], f["rf_ohm"]
    ratio = fine["limits_V"][side]/b["voltage_Vpk"]
    return dict(case=fine["case"], shunt_pF=q["pf"], low_ohm=q["low"], side=side, Cg_pF=q["Cg_pF"],
        trim_ohm=f["trim_ohm"], end_Rg_ohm=rg, end_Rf_ohm=rf,
        linear_to_limit_ohm=rf/((1+rf/rg)*ratio-1)-rg,
        first_Vpk=a["voltage_Vpk"], fine_Vpk=b["voltage_Vpk"], margin_V=b["margin_V"],
        step_change_V=b["voltage_Vpk"]-a["voltage_Vpk"], step_change_W=b["demand_W"]-a["demand_W"],
        cycle_change_V=b["final_cycle_change_V"], max_residual_W=b["error_W"],
        leg_Arms=b["rms_leg_A"], low_Arms=b["rms_low_A"], high_Arms=b["rms_high_A"], leg_Apk=b["peak_A"],
        winding_W=b["coil_W"], switches_W=b["switch_pair_W"], chokes_W=b["choke_pair_W"],
        bridge_W=b["demand_W"], filter_A=b["filter_A"], branch_A=.024+b["filter_A"]+b["demand_W"]/15,
        saved_transient=f["transient"], result_sha256=v.f.digest(fine))


def linear():
    x,y,z = (read(R/"evidence"/(key+".json")) for key in ("leg-linear","leg-bands","choke-plan"))
    checks = [abs(c["error"]) for t in x["rows"] for c in t["direct"]]
    bands = [c["error_relative"] for t in y["rows"] for c in t["checks"]]
    assert (len(checks),len(bands),len(z["rows"])) == (9,6,27)
    assert all(r["tested_pairs"]==1401*481 for r in z["rows"])
    chosen = z["rows"][0]["selected"]
    assert chosen["Cf_pF"]==1196 and chosen["Cg_pF"]==781
    return dict(max_gain_error=max(checks),max_band_relative_error=max(bands),
        tests_per_row=1401*481, minimum_selected_V={part:min(r["selected"]["worst_V"] for r in z["rows"]
        if r["part"]==part) for part in z["candidates"]}, pilot=chosen,
        pilot_score_V=chosen["worst_V"]-.35*chosen["change_dB"])


def assemble(model):
    if not __debug__ or not sys.dont_write_bytecode or not (model/"t05-leg").is_dir():
        raise RuntimeError("Use -B with assertions enabled and an existing solved model.")
    meter = v.Session(model)
    old = read(rev.PILOT)
    assert meter.inputs==old["generator"] and meter.fb==old["reported"]
    initial = [meter.get(q,True) for q in list(v.planned("screen"))[:2]]
    start = [meter.get(q,True) for q in fit.cases("screen")]
    fine = [meter.get(q,True) for q in fit.cases("fine")]
    assert start == old["cases"] and rev.summary(start)==old["values"]
    assert initial == old["rejected_fit"] and rev.summary(initial)==old["rejected_budget"]
    assert initial[0]["margin_V"]>0>initial[1]["margin_V"]
    assert len(start)==len(fine)==18
    rows = [paired(x,y) for x,y in zip(start,fine,strict=True)]
    assert len({r["saved_transient"] for r in rows})==18
    data = rev.summary(fine)
    scenarios = [{k:s[k] for k in ("rail_V","right_enabled","unmodeled_W","over","over_plus_30mA",
                    "plus_30mA_headroom_A")}|{"peak_A":s["peak"]["A"]} for s in data["budget"]["scenarios"]]
    nominal, = [s for s in scenarios if not s["right_enabled"] and s["rail_V"]==15 and not s["unmodeled_W"]]
    limit = data["budget"]["available_A"]
    assert nominal["over"]==sum(x["branch_A"]>limit for x in rows)
    assert abs(nominal["peak_A"]-max(x["branch_A"] for x in rows))<1e-12
    r = read(HERE/"evidence.json")
    assert r["records"]==r["fixed_inside"]==72
    files = [Path(__file__),rev.PILOT,HERE/"evidence.json",R/"evidence/wiper-range.json",
             R/"return-parts/evidence/comparison.json",R/"return-ripple/evidence/ripple.json"]
    for name,h in old["inputs"].items():
        assert sha(R/"signal"/name)==h
    scope = "Saved 20 kHz endpoints only. The two time steps share the calibration. No physical load assigned."
    return dict(scope=scope, sources={str(p.relative_to(R)):sha(p) for p in files}, linear=linear(),
        first_pass=old["values"]["passed"],fine_pass=data["passed"],rejected_margin_V=[a["margin_V"]for a in initial],
        first_min_V=old["values"]["minimum"]["margin_V"],fine_min_V=data["minimum"]["margin_V"],
        fixed_10uH_fine_min_V=r["grids"]["20000-2400"]["minimum_margin_V"],
        allowance_A=limit, budget=scenarios, rows=rows, hardware_verified=False,release=False)


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("model",type=Path)
    arg.add_argument("--check",action="store_true")
    args=arg.parse_args()
    with patch.object(v,"simulate",side_effect=RuntimeError("Stored records only")):
        result=assemble(args.model)
    text=json.dumps(result,indent=2,allow_nan=False,ensure_ascii=False)+"\n"
    if args.check:
        if OUT.read_text()!=text: raise SystemExit("Review changed inputs before rebuilding fine.json.")
    else:
        OUT.write_text(text)
    print("20 kHz verified",result["first_pass"],"first,",result["fine_pass"],"fine. Minimum fine margin",
          result["fine_min_V"],"V. Separate rejected pair",result["rejected_margin_V"])
