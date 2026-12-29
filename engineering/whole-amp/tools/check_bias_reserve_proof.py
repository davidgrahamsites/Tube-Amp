"""CB-438. Exercise the grid reserve with a metered low-energy branch load."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from bias_reserve_measurement import CAP_SENSE, SHUNT_SENSE, RSH, VREF, VERR, capacitance, decision
from check_grid_bias_hold import SIM, SENSE, HELD, MAINS, build_bases, replace_initials, traces
from check_hold_component_faults import physical
from check_hot_rated_protection import baseline
from check_output_bias_loss import IncompleteTransient
from check_output_shutdown import rolling

RESULT=SIM/"bias-reserve-proof.json"
START=.80
STOP=.85
RATE=4000.
NODES=("bias_out","bias_grid","hold_cap","proof_shunt","b_main","ot_pa","ot_pb","pa_w","pb_w","k_a","k_b")


def divider_loads():
    return (f"Vproofref proof_ref 0 {VREF}\n"
            f"Rproofup bias_out proof_ref {CAP_SENSE:g}\nRproofgrid bias_grid proof_ref {CAP_SENSE:g}\n"
            f"Rproofcap hold_cap proof_ref {CAP_SENSE:g}\nRproofi proof_shunt proof_ref {SHUNT_SENSE:g}\n")


def fixture(base, seeds, microfarads, fault):
    deck=replace_initials(physical(base,HELD[0]),seeds)
    old="Chold bias_grid 0 8u"
    assert deck.count(old)==1
    cap=max(microfarads,.0001)
    # Seed from the DC path including the capacitor-terminal voltmeter load.
    initial=(seeds["bias_grid"]/100000.+VREF/CAP_SENSE)/(1/100000.+1/CAP_SENSE)
    extra=f"Rholdbranch bias_grid hold_cap 100k\nChold hold_cap 0 {cap:g}u\n"
    extra+=divider_loads()+f".ic v(hold_cap)={initial:.12g}\n"
    ctrl = f"PWL(0 0 {START} 0 {START+1e-6} 1 {STOP} 1 {STOP+1e-6} 0)"
    if fault=="load open": ctrl="0"
    if fault=="load welded": ctrl="1"
    extra+=f"Vproofctrl proof_ctrl 0 {ctrl}\nSproof hold_cap proof_r proof_ctrl 0 proofswitch\n"
    extra+=".model proofswitch SW(Ron=2 Roff=1e12 Vt=.5 Vh=.05)\nRproofload proof_r proof_shunt 20k\nRproofshunt proof_shunt 0 2k"
    if fault=="cap short": extra+="\nRbadcap hold_cap 0 .1"
    if fault=="source failed": extra+="\nRbadbias bias_raw 0 .1"
    return deck.replace(old,extra)


def run_case(job,bases,seeds):
    v,c,f=job
    deck=fixture(bases[v],seeds[v],c,f)
    for step in (35e-6,17.5e-6,8.75e-6):
        try:
            t,w=traces(deck,3.85,step,NODES)
            break
        except IncompleteTransient:
            if step==8.75e-6:raise
    times=np.arange(round(3.85*RATE)+1)/RATE
    magnitudes=[-np.interp(times,t,w[n]) for n in NODES[:4]]
    up,grid,cap,shunt=magnitudes
    before=(times>=START-.015)&(times<START-.001)
    pulse=(times>=START+.005)&(times<=STOP-.005)
    post=times>=STOP+.005
    pre=[float(z[before].min()) for z in (up,grid,cap)]
    idle_i=float(np.max(abs(shunt[before]/RSH)))
    flat=[z[pulse] for z in magnitudes]
    bounds=capacitance(times[pulse],*flat[1:])
    ready=(up>=35.+VERR)&(grid>=35.+VERR)&(cap>=35.+VERR)&(abs(shunt/RSH)<50e-6)
    # Require all four indications on every sample in the same 50 ms recovery dwell.
    samples=round(.050*RATE)+1
    dwell=np.convolve((ready&post).astype(int),np.ones(samples,dtype=int),mode="valid")
    valid=np.flatnonzero(dwell==samples)
    recovered=float(times[valid[0]+samples-1]) if len(valid) else None
    result=decision(pre,idle_i,flat,bounds,recovered is not None)
    rp=float(next(line.split()[-1] for line in deck.splitlines() if line.startswith("RPA OT_PA PA_W ")))
    heat=[]
    for side in "ab":
        pa=w["ot_p"+side]; k=w["k_"+side]
        p=(w["p"+side+"_w"]-pa)*(pa-k)/rp
        avg=rolling(np.interp(times,t,p),round(.1*RATE))
        heat.append(float(avg[(times[round(.1*RATE)-1:]>=START)].max()))
    overlays={}
    for error in ("cap sense open","cap sense stuck","current sense stuck","invalid frame","release not seen"):
        # Open high-side sense wire pulls its buffered input back to VREF.
        pp=list(pre);window=[x.copy() for x in flat]
        if error=="cap sense open":
            pp[2]=-VREF;window[2][:]=-VREF
        if error=="cap sense stuck":window[2][:]=pre[2]
        if error=="current sense stuck":window[3][:]=0.
        b=capacitance(times[pulse],*window[1:])
        overlays[error]=decision(pp,idle_i,window,b,recovered is not None and error!="release not seen",error!="invalid frame")
    # Near the pulse, retain 1 ms samples. The recovery curve uses 10 ms samples.
    count=np.arange(len(times))
    take=((times>=.76)&(times<=.90)&(count%4==0))|((times>.90)&(count%40==0))
    return dict(mains_V=v,effective_uF=c,fault=f,step_us=step*1e6,deck_sha256=sha256(deck.encode()).hexdigest(),
                decision=result,pre_magnitudes_V=pre,bounds=bounds,post_dwell_s=recovered,
                max_plate_100ms_W=max(heat),minimum_grid_during_pulse_V=float(grid[pulse].min()),
                idle_shunt_A=idle_i,pulse_shunt_range_A=[float(shunt[pulse].min()/RSH),float(shunt[pulse].max()/RSH)],
                injected_readout_faults=overlays,trace=dict(time_s=times[take].tolist(),up_V=up[take].tolist(),
                    grid_V=grid[take].tolist(),cap_V=cap[take].tolist(),shunt_V=shunt[take].tolist()))


def main(models):
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        bases=build_bases(models,xml)
        seeds={}
        for v in MAINS:
            bare=physical(bases[v],0.)
            # The off-state load at the reservoir reaches the grid through its 100 kΩ branch.
            ref=(f"Vseedref seedref 0 {VREF}\nRseedup bias_out seedref {CAP_SENSE:g}\n"
                 f"Rseedgrid bias_grid seedref {CAP_SENSE:g}\nRseedcap bias_grid seedref {CAP_SENSE+100000:g}\n")
            t,w=traces(bare.replace(".end\n",ref+".end\n"),1.2,35e-6,SENSE[:10])
            seeds[v]={k:float(x[-1]) for k,x in w.items()}
            seeds[v]["bias_grid"]=float(w["bias_grid"][t>1.1].min())
        jobs=[(v,10.,"healthy") for v in MAINS]
        jobs += [(v,c,"healthy") for v in (198,242) for c in (2.2,6.8,8.,9.,11.,12.,15.)]
        jobs += [(242,c,f) for c,f in ((0.,"cap open"),(10.,"cap short"),(10.,"load open"),
                                        (10.,"load welded"),(10.,"source failed"))]
        with ProcessPoolExecutor(max_workers=6) as pool:
            rows=[]
            for r in pool.map(partial(run_case,bases=bases,seeds=seeds),jobs):
                rows.append(r);print(r["mains_V"],r["effective_uF"],r["fault"],r["decision"],flush=True)
    deps=[Path(__file__),Path(__file__).with_name("bias_reserve_measurement.py"),Path(__file__).with_name("check_grid_bias_hold.py"),Path(__file__).with_name("check_hold_component_faults.py"),SIM/"grid-bias-hold-branch.json",*(Path(m) for m in models)]
    RESULT.write_text(json.dumps(dict(checkpoint="CB-438",hardware_verified=False,scope="Warm quiet six-valve system, actual loaded bias circuit. Ideal test contact commanded for 50 ms and synchronous 4 kS/s observations. Input-referred error budgets require physical calibration. Includes a 20 µA grid leakage trial in addition to three sensed bias nodes. A positive proof only qualifies the modeled bias reserve.",source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in deps},rows=rows),indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("models",nargs=4)
    main(parser.parse_args().models)
