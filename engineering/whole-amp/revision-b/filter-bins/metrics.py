"""Arithmetic on saved T05 measurements. No simulation or storage access."""
from itertools import product
from math import isclose

SHUNTS = (0, 500, 1000)
LOWS = (.5, .6, .7)
GRIDS = ((20, 1200), (1000, 1200), (20000, 1200), (20000, 2400))
CHOKES = dict(reference=.0695, warm=.0695*(1+.00393*60), typical=.0604)
SWITCH = .09
LEG = SWITCH + CHOKES["reference"]


def same(a, b):
    if not isclose(a, b, rel_tol=2e-10, abs_tol=2e-13):
        raise ValueError((a, b))


def timing(q, cal):
    """Return the installed totals at calibration and after the timing drift."""
    before, after = (cal["corner"][k][5:7] for k in ("before", "after"))
    names = ("feedback", "reference")
    tol = q["allowance"]
    out = {}
    for k, values, x, y in zip(names, q["parts"], before, after, strict=True):
        u, x, y = sum(values), x*1e12, y*1e12
        assert any(isclose(u*(1+sgn*tol["timing"])+stray, x)
                   for sgn in (-1, 1) for stray in (0., tol["stray_pF"]))
        same(abs(x-y), u*.0018)
        out.update({k+"_pF": u, k+"_initial_pF": x, k+"_end_pF": y})
    return out


def fixed(name, rec, limits):
    q, c, y = (rec[k] for k in ("request", "calibration", "result"))
    tol, trim = q["allowance"], c["trim_ohm"]
    sign = q["edge"]*2-1
    assert (q["high"], q["rise"]) == ((166.9, 60.), (164.1, 0.))[q["edge"]]
    assert (tol["fixed"], tol["pot"], tol["track"], tol["divider"]) == (7500., 1000., .006, .0006)
    assert 110.6 < trim < .894*tol["pot"]-110.6
    same(c["effective_leg_ohm"], 7500+trim)
    same(c["drifted_leg_ohm"], 7500*(1-sign*.0006)+trim*(1-sign*.006))
    same(c["rf_ohm"], 38200*(1+sign*.0006))
    same(c["bridge_db"], 20+sign*.1)
    same(y["step_s"]*q["steps"]*q["hz"], 1.)
    assert limits == y["limits_V"]
    m = min(y["peak_V"]-limits[0], limits[1]-y["peak_V"])
    same(m, y["margin_V"])
    w = y["winding"]
    for side in ("low", "high"):
        same(w[side]["ohm"], q[side]*(1+.00393*q["rise"]))
        same(w[side]["watt"], w[side]["rms_A"]**2*w[side]["ohm"])
    same(y["winding_W"], w["low"]["watt"] + w["high"]["watt"])
    # The original monitor stores positive-leg RMS only. Estimate a symmetric pair.
    squared = 2*y["primary_leg_A"]**2
    return dict(case=name, shunt_pF=q["pf"], start_low_ohm=q["low"], edge=("lower", "upper")[q["edge"]],
        Hz=q["hz"], steps=q["steps"], observed_max_step_s=y["step_s"], plan=q["plan"], **timing(q,c),
        leakage_uH=c["leak_H"]*1e6, L_each_uH=10*(1+sign*tol["inductor"]),
        C_each_nF=680*(1+sign*tol["capacitor"]), start_high_ohm=q["high"], winding_rise_K=q["rise"],
        low_ohm=w["low"]["ohm"], high_ohm=w["high"]["ohm"], trim_ohm=trim,
        cal_Vrms=c["initial_Vrms"], initial_Rg_ohm=c["effective_leg_ohm"], end_Rg_ohm=c["drifted_leg_ohm"],
        end_Rf_ohm=c["rf_ohm"], end_dB=c["bridge_db"], min_Vpk=limits[0], max_Vpk=limits[1],
        output_Vpk=y["peak_V"], margin_V=m, last_cycle_change_V=y["last_cycle_change_V"],
        harmonics_2_to_10_pct=y["harmonics_percent"], leg_P_Arms=y["primary_leg_A"],
        low_Arms=w["low"]["rms_A"], high_Arms=w["high"]["rms_A"], high_Apk=y["peak_high_A"],
        low_W=w["low"]["watt"], high_W=w["high"]["watt"], winding_W=y["winding_W"],
        est_chokes_W=squared*CHOKES["reference"], est_switches_W=squared*SWITCH,
        est_conduction_W=y["winding_W"]+squared*LEG, key=rec["key"], cold=c["cold"],
        drifted=rec["after"], transient=y["transient_hash"])


def resistance(original, r, limit_A):
    """Keep both cycle-18 RMS currents. Use the larger cycle means for supply loading."""
    assert r["case"] == original["case"] and r["key"] == original["key"]
    assert [k["cycle"] for k in r["cycles"]] == [17, 18]
    same(r["choke_ohm_each"], CHOKES[r["variant"]])
    same(r["margin_V"], min(r["peak_V"]-original["min_Vpk"], original["max_Vpk"]-r["peak_V"]))
    for cycle in r["cycles"]:
        losses, rms = cycle["losses_W"], cycle["rms_A"]
        stored = sum(cycle["stored_W"].values())
        residual = cycle["output_W"]-sum(losses.values())-cycle["receiving_port_W"]-stored
        same(residual, cycle["error_W"])
        assert abs(residual) < 1e-5
        for leg, side in (("P", "positive"), ("N", "negative")):
            same(losses["switch_"+leg], SWITCH*rms[side]**2)
            same(losses["choke_"+leg], r["choke_ohm_each"]*rms[side]**2)
        for side in ("low", "high"):
            same(losses[side], original[side+"_ohm"]*rms[side]**2)
    output = max(y["output_W"] for y in r["cycles"])
    draw = max(y["filter_A"] for y in r["cycles"])
    current = .019+.004+.001+draw+output/15
    return dict(case=r["case"], variant=r["variant"], shunt_pF=original["shunt_pF"],
        start_low_ohm=original["start_low_ohm"], edge=original["edge"],
        choke_ohm=r["choke_ohm_each"], leg_ohm=SWITCH+r["choke_ohm_each"],
        output_Vpk=r["peak_V"], margin_V=r["margin_V"], leg_P_Arms=rms["positive"],
        leg_N_Arms=rms["negative"], low_Arms=rms["low"], high_Arms=rms["high"],
        winding_W=losses["low"]+losses["high"], chokes_W=losses["choke_P"]+losses["choke_N"],
        switches_W=losses["switch_P"]+losses["switch_N"], conduction_W=sum(losses.values()),
        max_cycle_output_W=output, max_cycle_filter_A=draw, U6_return_A=current,
        allowance_left_A=limit_A-current, max_balance_error_W=max(abs(y["error_W"]) for y in r["cycles"]),
        transient=r["deck"])


def group(rows):
    first = min(rows, key=lambda r:r["margin_V"])
    maxima = ("last_cycle_change_V", "harmonics_2_to_10_pct", "leg_P_Arms", "low_Arms",
              "high_Arms", "low_W", "high_W", "winding_W", "est_chokes_W", "est_switches_W",
              "est_conduction_W")
    return dict(count=len(rows), minimum_margin_V=first["margin_V"], narrowest=first["case"],
        window_Vpk=[first["min_Vpk"], first["max_Vpk"]],
        output_Vpk=[fn(r["output_Vpk"] for r in rows) for fn in (min, max)],
        maxima={k:max(r[k] for r in rows) for k in maxima})


def summarize(rows, trials):
    expected = set(product(SHUNTS, LOWS, ("lower", "upper"), GRIDS))
    actual = {(r["shunt_pF"], r["start_low_ohm"], r["edge"], (r["Hz"],r["steps"])) for r in rows}
    assert expected == actual and len(rows) == len(actual) == 72
    assert len({r["key"] for r in rows}) == len({r["case"] for r in rows}) == 72
    assert all(len({r[k] for r in rows}) == 54 for k in ("cold", "drifted", "transient"))
    assert len(trials) == 54 and len({r["transient"] for r in trials}) == 54
    assert len({(r["case"], r["variant"]) for r in trials}) == 54
    grids = {(f,n): [r for r in rows if (r["Hz"],r["steps"])==(f,n)] for f,n in GRIDS}
    pairs = [(x,y) for x,y in zip(grids[20000,1200],grids[20000,2400],strict=True)]
    assert len(pairs) == 18
    for x,y in pairs:
        assert all(x[k] == y[k] for k in ("trim_ohm","cold","drifted","transient"))
    delta = {k:max(abs(x[k]-y[k]) for x,y in pairs) for k in ("output_Vpk","leg_P_Arms","winding_W")}
    base = {x["case"]:x for x,y in pairs}
    variants = {v:[x for x in trials if x["variant"]==v] for v in CHOKES}
    assert all({r["case"] for r in v} == set(base) for v in variants.values())
    ref = variants["reference"]
    assert all(x["transient"] == base[x["case"]]["transient"] for x in ref)
    diff = {k:max(abs(x[k]-base[x["case"]][k]) for x in ref)
            for k in ("output_Vpk","margin_V","leg_P_Arms","winding_W")}
    assert max(diff.values()) < 1e-7
    fails = {v:{x["case"] for x in items if x["margin_V"]<0} for v,items in variants.items()}
    def ids(r):
        return (r["shunt_pF"],r["start_low_ohm"])
    shared = [{ids(base[k]) for k in fails[v]} for v in ("warm","typical")]
    bins = []
    for p in product(SHUNTS,LOWS):
        reg = [r for r in rows if ids(r)==p]
        cap = [r for r in trials if ids(r)==p]
        assert len(reg)==8 and len(cap)==6
        low = min(cap,key=lambda x:x["margin_V"])
        bins.append(dict(shunt_pF=p[0], start_low_ohm=p[1], timing_pF=[reg[0][k] for k in
             ("feedback_pF","reference_pF")], fixed_margin_V=[min(x["margin_V"] for x in reg if
             (x["Hz"],x["steps"])==g) for g in GRIDS], limit_case=low["case"], limiting=low["variant"],
             min_three_V=low["margin_V"], max_three_A=max(x["U6_return_A"] for x in cap),
             min_by_variant_V={v:min(x["margin_V"] for x in cap if x["variant"]==v) for v in CHOKES}))
    return dict(records=len(rows), fixed_inside=sum(r["margin_V"]>=0 for r in rows), distinct_decks_per_stage=54,
        trim_ohm=[fn(r["trim_ohm"] for r in rows) for fn in (min,max)],
        grids={f"{f}-{n}":group(z) for (f,n),z in grids.items()}, max_step_change=delta,
        max_reference_difference=diff, cases_by_timing=bins, voltage_failures={k:sorted(v) for k,v in fails.items()},
        failed_same_edge=sorted(fails["warm"] & fails["typical"]), failed_opposite_edges=sorted(
            (shared[0] & shared[1])-{ids(base[k]) for k in fails["warm"] & fails["typical"]}),
        supply={k:dict(peak_A=max(x["U6_return_A"] for x in v),over=sum(x["allowance_left_A"]<0 for x in v))
                for k,v in variants.items()})
