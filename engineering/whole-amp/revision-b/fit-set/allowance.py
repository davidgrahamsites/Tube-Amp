"""Price the T05 control draw once. Keep nominal, substituted and additional loss assumptions distinct."""
from pathlib import Path
from read_fit import R,read,sha,current
CLAMP=R/"control-recovery/results.json"
TERMS=("base","replace","add","fault")


def load():
    control=read(CLAMP)
    assert all(sha(R.parent/k)==v for k,v in control["sources"].items())
    assert not any(control[k] for k in ("release","hardware_verified","operation_authorized"))
    data=read(current.budget.TABLE)
    assert data["protection_trial_A"]==.001 and data["separate_analog_trial_A"]==.004
    case=control["options"]["trial"]
    r=case["R10_R13_R15_feed_other_shunts_ohm"]
    assert r==[10000.,10000.,43200.,102000.,34800.]
    a=control["assumptions"]
    assert a["tolerance_percent"]==1 and a["reverse_per_junction_uA"]==8.
    def bounds(rail):
        assert 14.25<=rail<=15.75
        # Both sources, the two high pin feeds and a possible FAULTZ pull.
        broad=rail*(1/r[0]+1/r[1]+2/r[3])/.99+3*a["reverse_per_junction_uA"]*1.e-6
        fault=rail/(.99*100000.)
        return dict(base=0.,replace=broad-.001,add=broad,fault=broad+fault)
    test=bounds(15.75)
    assert abs(test["add"]*15750-case["heat"]["broad_mW"])<1.e-10
    assert abs(test["fault"]*15750-case["heat"]["broad_with_fault_mW"])<1.e-10
    return bounds


def draw(mode,v):
    fixed=mode["pvcc_A"]+mode["analog_and_protection_A"]
    assert abs(mode["analog_and_protection_A"]-.005)<1.e-11
    return fixed+v["filter_A"]+(v["demand_W"]+mode["unmodeled_W"])/mode["rail_V"]


def compare(rows,levels):
    result=current.budget_cases(rows)
    heads=result["scenarios"]
    bounds=load()
    assert result["available_A"]==levels["0"] and len(heads)==12
    assert len({(t["rail_V"],t["right_enabled"],t["unmodeled_W"])for t in heads})==12
    for row in heads:
        base=[draw(row,x)for x in rows]
        peak=max(base)
        assert abs(peak-row["peak"]["A"])<1.e-11 and rows[base.index(peak)]["name"]==row["peak"]["test"]
        terms=bounds(row["rail_V"])
        row["adjustments_A"]=terms
        row["under"]={label:{k:sum(a+terms[label]<=v for a in base)for k,v in levels.items()}for label in TERMS}
        assert row["under"]["base"]["0"]==len(rows)-row["over"]
    totals={}
    for label in TERMS:
        under={k:sum(t["under"][label][k] for t in heads) for k in levels}
        amp=lambda h:h["peak"]["A"]+h["adjustments_A"][label]
        x=max(heads,key=amp)
        totals[label]=dict(within=under,peak_A=amp(x),extra_A=amp(x)-levels["0"],test=x["peak"]["test"],
            mode=heads.index(x),reserve_A={k:v-amp(x)for k,v in levels.items()})
    return dict(budget=result,checks=len(rows)*len(heads),summary=totals,limits_A=levels)
