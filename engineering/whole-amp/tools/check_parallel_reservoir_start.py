"""CB-481. Compare the 600 V parallel reservoir with the series bank at cold start."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from check_cold_preamp_sequence import circuit, decide, eligibility, END, REQUEST, sample, TIMES
from check_ht_precharge import simulate
from check_screen_start_clamp import read_model

HERE = Path(__file__).resolve().parent
SIM = HERE.parent / "simulation"
REFERENCE = SIM / "cold-preamp-sequence.json"


def configure(text, *, series, factor, leakage, **kwargs):
    text = circuit(text, **kwargs)
    if series:
        return text
    # The former midpoint is now just the junction of two 220 kΩ series
    # resistors. The independent shutdown monitors require a new circuit.
    for old, new in (("C29 main mid", "C29 main 0"), ("C30 mid 0", "C30 main 0")):
        old_line = f"{old} {220*factor}u"
        if text.splitlines().count(old_line) != 1:
            raise ValueError(f"Expected exactly one original capacitor: {old_line}")
        text = text.replace(old_line, f"{new} {56*factor}u")
    if leakage:
        lumped_r = 600 / (2 * 3 * np.sqrt(56*600) * 1e-6)
        text = text.replace(".end", f"Rcan_leak main 0 {lumped_r:.9g}\n.end")
    return text


def trial(job):
    row, model, params, series, leakage, step = job
    selector, line, corner = row["selector_V"], row["mains_V"]/row["selector_V"], row["paired_corner"]
    hz = 60 if selector == 120 else 50
    diode_kwargs = dict(selector=selector, corner=corner, heater_fraction=row["heater_resistance_fraction"],
        cmd=f"PWL(0 0 {REQUEST} 0 {REQUEST+.00001} 1)", load=row["preload_ohm"], front=row["ballast_ohm"])
    metrics = {}
    def charge(t, shunt, heater, contact, bank, frequency):
        last = t >= END - 1/frequency
        metrics.update(bank_last_ripple_pp_V=float(np.ptp(bank[last])),
                       bank_final_cycle_mean_V=float(np.mean(bank[last])))
        return sample(TIMES,t,shunt,heater,contact,bank,frequency)
    def preamp(t,raw,pre,early,href):
        return eligibility(t,raw,pre,params,REQUEST,hz)
    route = partial(configure, series=series, factor=1+corner*.20,leakage=leakage,**diode_kwargs)
    power = simulate((selector,row["phase_deg"],680*(1+.01*corner),TIMES[1]+.006,"timed"),
        end=END,bank_factor=1+corner*.20,film_factor=1+corner*.1,
        guard_model=model,contact_ohm=.5,line_scale=line,sample_step_s=step,
        stages=[(TIMES[0]+.006,180*(1+.01*corner))],supply_change=route,charge_probe=charge,preamp_probe=preamp)
    stages=[]
    for i, mark in enumerate(power["independent_charge"]):
        stages.append(dict(**mark, voltage_current=decide(mark,i,1.)["always"],
            live_margin_A=mark["small_half_A"]-params["analogue"]["live"]["max_A"],
            peak_margin_A=params["analogue"][("first","final")[i]]["min_A"]-mark["peak_A"]))
    result=dict(selector_V=selector,mains_V=row["mains_V"],phase_deg=row["phase_deg"],corner=corner,
        heater_fraction=row["heater_resistance_fraction"],series_control=series,rated_leakage_sensitivity=leakage,
        max_step_s=step, stages=stages, dwell_margin_s=power["preamp"]["conditional_margin_to_request_s"],
        bank_peak_V=power["main_max_V"], peak_winding_A=power["peak_winding_A"],
        max_cycle_winding_A=power["max_1cycle_A"], **metrics)
    result["permitted"] = result["dwell_margin_s"]>0 and all(
        stage["voltage_current"] and min(stage["peak_margin_A"],stage["live_margin_A"])>0 for stage in stages)
    if series:
        result["max_control_stage_error_A"] = max(abs(x[k]-y[k]) for x,y in zip(stages,row["stages"],strict=True)
                                                 for k in ("peak_A","live_margin_A","peak_margin_A","small_half_A"))
        assert result["max_control_stage_error_A"] < 1e-8
        assert abs(result["dwell_margin_s"]-row["rail"]["conditional_margin_to_request_s"])<1e-6
    return result


def tightest(row):
    return min(min(s["peak_margin_A"],s["live_margin_A"]) for s in row["stages"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("us1m",type=Path)
    args=parser.parse_args()
    model=read_model(args.us1m)
    previous=json.loads(REFERENCE.read_bytes())
    base=previous["rows"]
    assert len(base)==32
    jobs=[(row,model,previous["params"],False,leakage,.0001) for row in base for leakage in (False,True)]
    jobs.extend((base[k],model,previous["params"],True,False,.0001) for k in (0,23))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(trial,jobs))
        candidates=[i for i,r in enumerate(rows) if not r["series_control"]]
        refine_indices=sorted({min(candidates,key=lambda i:tightest(rows[i])),
                               max(candidates,key=lambda i:rows[i]["max_cycle_winding_A"])})
        fine=list(pool.map(trial,[(*jobs[i][:-1],.000025) for i in refine_indices]))
    paths=[REFERENCE, Path(__file__), *(HERE/p for p in ("check_cold_preamp_sequence.py",
        "check_ht_precharge.py","check_early_rail_start.py","check_main_winding_supply.py",
        "check_charge_agreement.py","check_charge_winding_permit.py","check_screen_start_clamp.py"))]
    record=dict(checkpoint="CB-481",hardware_verified=False,
        scope="CB-358 empty-capacitor, cold-valve start. No playing load, ESR or individual capacitor current-sharing model. The two 220k resistors still draw through 440k total. The old midpoint monitor and restart interlock need new wiring.",
        rated_voltage_V=600,nominal_parallel_uF=112,can_leakage_reference_A=float(3*np.sqrt(56*600)*1e-6),
        rubycon_url="https://www.rubycon.co.jp/wp-content/uploads/catalog/aluminum-catalog.pdf#page=125",
        us1m_sha256=sha256(args.us1m.read_bytes()).hexdigest(),
        source_sha256={str(p.relative_to(HERE.parents[2])):sha256(p.read_bytes()).hexdigest() for p in paths},
        candidate_count=len(candidates),candidate_passed=sum(rows[i]["permitted"] for i in candidates),
        original_controls=[r for r in rows if r["series_control"]],rows=[rows[i] for i in candidates],
        refined=[dict(coarse_index=i,result=r) for i,r in zip(refine_indices,fine,strict=True)])
    (SIM/"parallel-reservoir-start.json").write_text(json.dumps(record,indent=1,allow_nan=False)+"\n")
    print(record["candidate_passed"],"/",len(candidates),"cold starts",flush=True)

if __name__=="__main__":
    main()
