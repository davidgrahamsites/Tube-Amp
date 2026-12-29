"""CB-473. Match protected full toe to the saved panel using the LM13700 output amplifier."""
import argparse
from itertools import product
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np


import check_expression_output_resistor as previous
import check_loaded_expression_audio as base

OUT = base.RESULTS/"panel-wet-calibration.json"
FREQ = np.arange(20,20001,20)
FIXED = 200000.
POT = 50000.
TRIM = json.loads((base.RESULTS/"trim-screen.json").read_bytes())["calibrated_fractions"]["150000"]
PREV_BIAS = json.loads((base.RESULTS/"settled-bias.json").read_bytes())["cases"]
SEEDS = {r["case"]["target"]:r["final"]["acin"] for r in PREV_BIAS if r["name"] in ("15-0","15-2.5","15-4.9","15-5")}
NODES = base.NODES
IDX = FREQ.tolist().index(1000)


def bracketed_zero(fun, low, high, xtol):
    ylow, yhigh = fun(low), fun(high)
    assert ylow < 0 < yhigh
    last = None
    for _ in range(20):
        mid = low - ylow*(high-low)/(yhigh-ylow)
        value = fun(mid)
        if abs(value) < 1e-9 or (last is not None and abs(mid-last) < xtol):
            return mid
        if value < 0:
            low, ylow = mid, value
        else:
            high, yhigh = mid, value
        last = mid
    raise ArithmeticError("Feedback adjustment did not converge")


def feedback(deck, total, cf, specs):
    # The wiper is strapped to an end. The two elements carry exactly the
    # same current; the interior connection has no external lead. Use their
    # resistance sum. The separate CF sweep brackets capacitance across the pair.
    deck = base.change(deck,"RF io out 215k",f"RF io out {total:.12g}")
    deck = base.change(deck,"CF io out 10p",f"CF io out {cf:.12g}p")
    for old,new in specs:
        deck=base.change(deck,old,new)
    return deck


def ac_cell(total, target, cf=10., changes=(), seed_V=None):
    # Reuse the measured settling seeds and CB450's loaded two-port rejoin.
    seed=float(np.interp(target, list(sorted(SEEDS)), [SEEDS[t] for t in sorted(SEEDS)]))
    if seed_V is not None:
        seed=float(seed_V)
    original=base.bias.deck
    with patch.object(base.bias,"deck",lambda case:feedback(original(case),total,cf,changes)):
        _, (matrix,dc)=base.cell((target,seed))
    return matrix,dc


def large_signal(total, amplitude, hz, rail, load, steps=256):
    seed=SEEDS[0]
    case=dict(target=0,trim_fraction=TRIM,trim_resistance=150000,rail=rail,amplitude=amplitude,hz=hz)
    deck=feedback(base.bias.deck(case),total,10.,())
    deck=base.change(deck,"RLOAD out 0 110k", f"RLOAD out 0 {load}")
    # A steady offset ahead of the input coupling capacitor leaves its DC output
    # unchanged. Use the measured settled far-plate voltage to minimize artificial startup.
    deck=base.change(deck,f"VIN in 0 DC 0 AC 1 SIN(0 {amplitude} {hz})",
                     f"VIN in 0 DC {seed} AC 1 SIN({seed} {amplitude} {hz})")
    sp=base.sp
    sp.load(deck)
    try:
        sp.cmd("optran 0 0 0 1u 2m 0")
        sp.cmd("op")
        sp.cmd("save v(out) v(in) v(plus) v(minus) v(db) v(abc)")
        stop=16/hz
        step=1/(hz*steps)
        sp.cmd(f"tran {step:.15g} {stop:.15g} 0 {step:.15g}")
        t=np.asarray(sp.vector("time"))
        assert t[-1]>=stop*(1-1e-8)
        grid=np.arange(8*1024)/(hz*1024)+8/hz
        wave=np.interp(grid,t,np.asarray(sp.vector("v(out)")))
        a=2*abs(np.fft.rfft(wave))/len(wave)
        high=float(wave.max()); low=float(wave.min())
        cycle_spread=float(np.max(abs(wave[-1024:]-wave[-2048:-1024])))
        return dict(rail_V=rail,input_Vpk=amplitude,hz=hz,load_ohm=load,rf_ohm=total,steps=steps,
                    frequency_fundamental_Vpk=float(a[8]),thd_pct=float(100*np.linalg.norm(a[16:80:8])/a[8]),
                    output_max_V=high,output_min_V=low,rail_room_V=min(rail-high,rail+low),
                    last_cycle_spread_V=cycle_spread)
    finally:
        sp.cmd("destroy all");sp.cmd("remcirc")


def dense_host(job):
    base.FREQ=FREQ
    state=job[2]
    response=previous.checked_host(job)[1][0]
    print(f"Loaded amplifier {state} complete", flush=True)
    return state,response


def main(sic,diode):
    old=json.loads(previous.OUT.read_bytes())
    controls=json.loads((base.RESULTS/"pedal-port-validation.json").read_bytes())
    src=json.loads(previous.BASE.read_bytes())
    for f in (sic,diode):
        assert previous.file_hash(f)==src["inputs_sha256"][f.name]
    base.FREQ=FREQ
    with ProcessPoolExecutor(max_workers=2,max_tasks_per_child=1) as pool:
        hosts=dict(pool.map(dense_host,[(sic,diode,state,560) for state in ("active","muted")]))
    old_full=hosts["active"]["stock","tank"]
    i_sp=NODES.index("speaker"); i_wet=NODES.index("wetbuf"); i_rec=NODES.index("recout")
    def transfer(m, source="tank", state="active"):
        return base.connect(hosts[state],m,source)
    def error(total):
        candidate=transfer(ac_cell(total,0)[0])
        return float(abs(candidate[IDX,i_sp])/abs(old_full[IDX,i_sp])-1)
    total=float(bracketed_zero(error,202550.,242000.,xtol=.01))
    print(f"Nominal full-toe match {total:.2f} ohm",flush=True)
    selected,dc=ac_cell(total,0)
    old_targets=[r for r in old["rows"] if r["state"]=="active" and r["source"]=="tank" and r["target_V"]==0]
    expected=np.array([[complex(*f[n]) for n in NODES] for f in old_targets[0]["transfer_560_V_per_V"]])
    before=transfer(ac_cell(215000.,0)[0])
    np.testing.assert_allclose(before[np.array(old["frequencies_Hz"])//20-1],expected,rtol=1e-7,atol=2e-9)
    full=transfer(selected)
    compare=lambda a,b:20*np.log10(np.abs(a)/np.abs(b))
    alt=np.array([[complex(*f[n]) for n in NODES] for f in old["rows"][next(i for i,r in enumerate(old["rows"]) if r['state']=='active' and r['source']=='tank' and r['target_V'] is None)]["transfer_560_V_per_V"]])
    np.testing.assert_allclose(abs(old_full[np.array(old["frequencies_Hz"])//20-1,i_sp]),abs(alt[:,i_sp]),rtol=1e-5,atol=5e-7)
    curve=compare(full[:,i_sp],old_full[:,i_sp])
    bands=[]
    for lo,hi in [(40,5000),(5000,10000),(10000,20000)]:
        ix=(FREQ>=lo)&(FREQ<=hi); b=curve[ix];bands.append(dict(low_Hz=lo,high_Hz=hi,min_dB=float(b.min()),max_dB=float(b.max())))
    # The supplied ±1% parts and the 1% contact/end allowance bound the common usable trim interval.
    limit_low=FIXED*1.01+POT*1.10*.01
    limit_high=FIXED*.99+POT*.90*.99
    stops=[dict(ohm=r,nominal_model_delta_dB=float(20*np.log10(1+error(r)))) for r in (limit_low,limit_high)]
    sensitivity=[]
    for ref, rail, sign in product((4.75,5.25),(12,15),(-1,1)):
        # Stack independent RIN, emitter resistor and diode mirror feed to raise/lower gain together.
        changes=[("VREF ref 0 5",f"VREF ref 0 {ref}"),("VP vp 0 15",f"VP vp 0 {rail}"),
                 ("VN vn 0 -15",f"VN vn 0 {-rail}"),("RIN acin minus 100k",f"RIN acin minus {100000*(1-sign*.01)}"),
                 ("RBE ref be 10k",f"RBE ref be {10000*(1-sign*.01)}"),("RDR dref 0 4.32k",f"RDR dref 0 {4320*(1+sign*.01)}")]
        @lru_cache(maxsize=20)
        def level(r,voltage):
            matrix,_=ac_cell(r,voltage,changes=changes)
            return abs(transfer(matrix)[IDX,i_sp])/abs(old_full[IDX,i_sp])
        a,b=level(limit_low,0),level(limit_high,0)
        needed=float(bracketed_zero(lambda r:level(r,0)-1,limit_low,limit_high,xtol=.1)) if a<=1<=b else None
        heel=level(needed or total,ref)
        print(f"VREF {ref} V / rails {rail} V / sign {sign}: {needed} ohm",flush=True)
        sensitivity.append(dict(Vref=ref,rails=rail,gain_part_sign=sign,low_stop_ratio=a,high_stop_ratio=b,required_ohm=needed,heel_fraction_of_stock=heel))
    cases=[]
    for v in (0,2.5,5):
        m,d=ac_cell(total,v)
        wet=transfer(m)
        dry=transfer(m,"pedal")
        off=transfer(m,state="muted")
        dryref=hosts["active"]["stock","pedal"]
        cases.append(dict(target_V=v,dc_WET_BUF_V=d["out"],wet_at_1k_to_stock=float(abs(wet[IDX,i_sp])/abs(old_full[IDX,i_sp])),
                          dry_max_complex_change_V_per_V=float(np.max(abs(dry[:,i_sp]-dryref[:,i_sp]))),
                          dry_max_dB=float(np.max(abs(compare(dry[:,i_sp],dryref[:,i_sp])))),
                          muted_wet_1k_V_per_V=float(abs(off[IDX,i_sp]))))
    by_f=[]
    for hz,curve_val,pre in zip(FREQ,curve,compare(before[:,i_sp],old_full[:,i_sp])):
        by_f.append([int(hz),float(pre),float(curve_val)])
    capacitor=[]
    for cf in (9.5,10.5,13.5):
        m,_=ac_cell(total,0,cf)
        vals=compare(transfer(m)[:,i_sp],old_full[:,i_sp])
        capacitor.append(dict(total_feedback_pF=cf,error_dB={str(f):float(vals[f//20-1]) for f in (40,80,1000,5000,10000,20000)}))
    check=pickup_reference()
    selected_rows=[r for r in controls["tolerance"] if r["fault"]=="healthy" and r["electrical_position"] in (0,1)]
    assert [r["wet_command_range"] for r in selected_rows]==[[0.,0.],[1.,1.]]
    route=[]
    for x in controls["selector_states"]:
        if x["toggle"]=="expression" and x["panel_position"]==0 and x["electrical_pedal_position"]==1:
            route.append(x)
    assert len(route)==2 and sorted(x["wet_command"] for x in route)==[0.,1.]
    jobs=[(total,amp,hz,rail,load) for amp,hz,rail,load in
          [(1,1000,15,110000),(8,80,12,110000),(8,1000,12,110000),(8,5000,12,110000),
           (8,10000,12,110000),(8,1000,15,110000),(8,1000,12,10000),(10,1000,12,110000),(10,1000,15,110000)]]
    powers=[]
    for job in jobs:
        result=large_signal(*job)
        print(f"Transient {job[1:]}: {result['rail_room_V']:.4g} V to the nearest rail",flush=True)
        powers.append(result)
    powers.append(large_signal(total,10,1000,12,110000,512))
    powers.append(large_signal(limit_high,10,1000,12,110000))
    assert all(np.isfinite(r['thd_pct']) for r in powers)
    sources=[previous.OUT,previous.BASE,base.RESULTS/"pedal-port-validation.json",base.RESULTS/"settled-bias.json",base.RESULTS/"trim-screen.json",
             base.AMP/"simulation/spring-pickup-budget.json",Path(base.__file__),Path(previous.__file__),Path(base.bias.__file__),base.bias.ota.OTA,base.bias.ota.OP]
    record=dict(checkpoint="CB-473",native_adopted=False,hardware_verified=False,sha256={f.name:previous.file_hash(f) for f in sources},
        method="Paired loaded 560 ohm panel and candidate wet transfer. 20 Hz steps to 20 kHz. Nominal 27 C small-signal amplifier; large signals drive only the gain cell with its stated output load.",
        reference=check,trim=dict(fixed_ohm=FIXED,pot_ohm=POT,nominal_required_ohm=total,pot_fraction=(total-FIXED)/POT,
            common_low_ohm=limit_low,common_high_ohm=limit_high,stops=stops,dc_trim_fraction=TRIM),
        curve_columns=["Hz","215k_vs_stock_dB","trimmed_vs_stock_dB"],curve=by_f,bands=bands,
        capacitive_sensitivity=capacitor,component_sensitivity=sensitivity,control_cases=cases,
        controller_endpoints=selected_rows,panel_zero_pedal_toe_fallback=route,
        example=dict(pickup_input_Vpk=.01,stock_REC_OUT_Vpk=float(abs(old_full[IDX,i_rec])*.01),stock_WET_BUF_Vpk=float(abs(old_full[IDX,i_wet])*.01),stock_speaker_Vpk=float(abs(old_full[IDX,i_sp])*.01),
                     candidate_REC_OUT_Vpk=float(abs(full[IDX,i_rec])*.01),candidate_WET_BUF_Vpk=float(abs(full[IDX,i_wet])*.01),candidate_speaker_Vpk=float(abs(full[IDX,i_sp])*.01)),
        cell_transients=powers)
    OUT.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    print(total,stops,bands,cases,[(r["required_ohm"],r["heel_fraction_of_stock"]) for r in sensitivity],flush=True)


def pickup_reference():
    return json.loads((base.AMP/"simulation/spring-pickup-budget.json").read_bytes())["reference_10mV"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("sic",type=Path);p.add_argument("diode",type=Path)
    a=p.parse_args();main(a.sic,a.diode)
