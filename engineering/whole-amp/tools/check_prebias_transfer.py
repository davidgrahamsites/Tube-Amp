"""CB-439. Replay a pre-start proof and overlap with the original bias tap."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import subprocess

import numpy as np
import spice_runtime as sp
from bias_reserve_measurement import capacitance, decision
from check_grid_bias_hold import build_bases
from check_hot_rated_protection import baseline

SIM = Path(__file__).resolve().parents[1]/"simulation"
PROOF, MAIN, RELEASE, END = 5., 10., 11., 13.
RATE = 4000
# ±2% set, ±0.5% line, ±1.2% load, 0.02%/K × 60 K. Reserve the
# full 100 mV peak-to-peak noise figure independently on each half.
SPAN = 48*(.02+.005+.012+.0002*60) + 2*.100
SELECT = ("R40 ","D7 ","C28 ","R39 ","C27 ","R38 ","Rtrim ","R503 ",
          "Bcurrent ","Gz ",".model hvrect ")


def fixture(base, mains, c, sign, fault, cout):
    stage = [s for s in base.splitlines() if s.startswith(SELECT)]
    assert len(stage) == len(SELECT)
    bav = re.search(r"(?mi)^\.MODEL DI_BAV199 .*\n\+[^\n]+",base)[0]
    turns=float(next(l.split()[-1] for l in base.splitlines() if l.startswith("Et ")))
    copper=float(next(l.split()[-1] for l in base.splitlines() if l.startswith("Rt ")))
    hz=60 if mains<150 else 50
    amp=0. if fault=="main bias missing" else np.sqrt(2)*mains*turns
    vdc=0. if fault=="converter absent" else (48+sign*SPAN)/(2 if fault=="one output missing" else 1)
    cap=1e-4 if fault=="open reserve" else c
    short = "Rbad cap 0 .1" if fault=="shorted reserve" else ""
    # Low magnitude uses the high series-leg and low grounded-leg endpoints.
    series=6800*(1-sign*.01)
    ground=39000*(1+sign*.01)
    turnoff=END+1 if fault=="converter remains on" else RELEASE
    return f"""Renegade CB-439 independent bias fixture
Vtap source 0 SIN(0 {amp} {hz} {MAIN})
Rt source bias_tap {copper}
{chr(10).join(stage)}
{bav}
Dmain grid bias_out DI_BAV199
Viso modin 0 PWL(0 0 .02 {-vdc})
Vswitch on 0 PWL(0 1 {turnoff} 1 {turnoff+.00001} 0)
Sout modin neg48 on 0 contact
.model contact SW(Ron=2 Roff=1e12 Vt=.5 Vh=.01)
Coutput neg48 0 {cout}u
Rseries neg48 pre {series}
Rground pre 0 {ground}
Dpre grid pre DI_BAV199
Rbleed grid 0 2.09meg
Bleak 0 grid I=20u*min(1,max(0,-V(grid)))
Rbranch grid cap 100k
Chold cap 0 {cap}u
{short}
Vref ref 0 1.65
Ra pre ref 10.12meg
Rm bias_out ref 10.12meg
Rg grid ref 10.12meg
Rc cap ref 10.12meg
Ri shunt ref 1.32meg
Vtest test 0 PWL(0 0 {PROOF} 0 {PROOF+.000001} 1 {PROOF+.05} 1 {PROOF+.050001} 0)
Stest cap test_r test 0 contact
Rtest test_r shunt 20k
Rsh shunt 0 2k
.options method=gear reltol=1e-5
.save v(pre) v(grid) v(cap) v(shunt) v(bias_out) v(neg48)
.tran 100u {END} 0 100u
.end
"""


def dwell(times, ok, earliest):
    samples=round(.05*RATE)+1
    windows=np.convolve((ok&(times>=earliest)).astype(int),np.ones(samples,dtype=int),"valid")
    found=np.flatnonzero(windows==samples)
    return float(times[found[0]+samples-1]) if len(found) else None


def run(job):
    base,v,c,sign,fault,cout=job
    deck=fixture(base,v,c,sign,fault,cout)
    sp.cmd("destroy all")
    sp.load(deck)
    sp.cmd("run")
    ts=np.asarray(sp.vector("time"));assert ts[-1]>=END-1e-7,sp.logs[-6:]
    t=np.arange(END*RATE+1)/RATE
    pre,grid,cap,shunt,main,source=[-np.interp(t,ts,sp.vector("v("+n+")")) for n in ("pre","grid","cap","shunt","bias_out","neg48")]
    before=(t>=PROOF-.05)&(t<PROOF)
    during=(t>=PROOF+.005)&(t<=PROOF+.045)
    recovered=(t<MAIN)&(np.abs(shunt/2000)<50e-6)
    initial=[]
    for y in (pre,grid,cap):
        recovered &= (y>=35.05)&(y<=47.95)
        initial.append(float(y[before].max() if y[before].max()>47.95 else y[before].min()))
    first=dwell(t,recovered,0.)
    post=dwell(t,recovered,PROOF+.055)
    flat=[y[during] for y in (pre,grid,cap,shunt)]
    b=capacitance(t[during],*flat[1:])
    proof=decision(initial,float(np.max(np.abs(shunt[before]/2000))),flat,b,post is not None)
    # Main voltage must be valid independently of the still-enabled auxiliary.
    main_valid=(main>=35.05)&(main<=47.95)
    main_ready=dwell(t,main_valid&(t<RELEASE),MAIN)
    normal=main_valid&(grid>=35.05)&(grid<=47.95)&(cap>=35.05)&(cap<=47.95)
    # At least 5 V reverse bias on the auxiliary branch. The fixed 30 V
    # ceiling also prevents an active auxiliary source masquerading as off.
    reverse=normal&(pre<=29.95)&(grid-pre>=5.10)
    released=dwell(t,reverse,RELEASE)
    allow=proof=="reserve ready" and main_ready is not None and released is not None
    row=dict(mains_V=v,C_uF=c,output_cap_uF=cout,source_end=sign,fault=fault,
             timing_s=dict(first_charged=first,post_proof=post,main_ready=main_ready,release_proved=released),
             preflight=proof,play_allowed=allow,estimated=b,minimum_grid_handoff_V=float(grid[(t>=MAIN)&(t<=END)].min()),
             settled_main_V=float(main[t>=END-.1].mean()),settled_grid_V=float(grid[t>=END-.1].mean()),
             scope="Scheduled stimuli exercise every boundary even in failing cases. Permission is the evaluated sequence result.",
             deck_sha256=sha256(deck.encode()).hexdigest())
    if v==198 and c==10 and sign==-1 and (fault in ("healthy","converter remains on","main bias missing")):
        idx=np.arange(0,len(t),40)
        row["trace"]={name:val[idx].tolist() for name,val in (("time_s",t),("aux_V",pre),("grid_V",grid),("cap_V",cap),("main_V",main))}
    return row


def main(models):
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        bases=build_bases(models,xml)
    jobs=[(bases[v],v,c,sg,"healthy",cout) for v,c,sg,cout in product(bases,(9,10,11),(-1,1),(.5,10))]
    faults=("one output missing","converter absent","open reserve","shorted reserve","main bias missing","converter remains on")
    jobs.extend((bases[198],198,10,-1,f,10) for f in faults)
    with ProcessPoolExecutor(max_workers=5) as pool:
        rows=list(pool.map(run,jobs))
    deps=[Path(__file__),Path(__file__).with_name("bias_reserve_measurement.py"),SIM/"bias-reserve-proof.json",*(Path(m) for m in models)]
    record=dict(checkpoint="CB-439",hardware_verified=False,part="XP Power JCE0324D24",
                output_range_V=[48-SPAN,48+SPAN],source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in deps},
                native_quiet_base_hashes={v:sha256(b.encode()).hexdigest() for v,b in bases.items()},rows=rows,
                scope="Bias subcircuit extracted from verified coupled bases. Uses each mains tap ratio and winding resistance, native clamp, two diode paths, shared grid bus, calibrated proof fixture and ideal controlled converter envelope. No output tubes, socket continuity, primary magnetizing inrush, switch faults outside the six named cases, physical main/screen isolation or measured converter decay.")
    (SIM/"independent-bias-transfer.json").write_text(json.dumps(record,indent=1,allow_nan=False)+"\n")
    print("Healthy",sum(r["play_allowed"] for r in rows if r["fault"]=="healthy"),"of",len(jobs)-len(faults))
    for r in rows[-len(faults):]:print(r["fault"],r["preflight"],r["play_allowed"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("models",nargs=4)
    main(p.parse_args().models)
