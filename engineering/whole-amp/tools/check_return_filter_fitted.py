"""CB-441. Replay the nominated filter assemblies from the pedal to the tube mixer."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_return_pedal_pwm import CARRIER_US, STOP_US, switching_leg, pwl
from check_return_equalizer_trim import assemble
from check_return_bridge_waveform import change, sp, SIM
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import TONES, nominal_parts, apply_parts, model_paths


def waveform(deck,hz,step,nodes):
    stop=18/hz
    sp.load(deck)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save "+" ".join(f"v({n})" for n in nodes))
        sp.cmd(f"tran {step:.12g} {stop:.12g} 0 {step:.12g}")
        ts=np.asarray(sp.vector("time"))
        if ts[-1]<stop-1e-10:raise RuntimeError((hz,step,ts[-1],sp.logs[-6:]))
        waves={n:np.array(sp.vector(f"v({n})")) for n in nodes}
        assert all(np.isfinite(y).all() for y in waves.values())
        return ts,waves
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def levels(ts,wave,hz):
    phase=np.arange(8192)/8192
    t=(17+phase)/hz
    y=np.interp(t,ts,wave)
    coef=2*np.fft.rfft(y-y.mean())/len(y)
    prior=np.interp(t-1/hz,ts,wave)
    return dict(fundamental_Vpk=float(abs(coef[1])),last_cycle_change_V=float(max(abs(y-prior))),
                harmonics_2to10_percent=float(100*np.linalg.norm(coef[2:11])/abs(coef[1])))


def test(args):
    models,name,parts,hz,side,step_ns,extra_pf=args
    deck=apply_parts(assemble(models,91),parts)
    stimulus=f"Bpedal pedal 0 V=1.35*min(time*{hz}/2,1)*sin(2*pi*{hz}*time)"
    deck=change(deck,"VINPUT pedal 0 DC 0 AC 1",stimulus)
    av=deck
    for suffix,gain in (("p",5),("n",-5)):
        av=change(av,f"Esrc{suffix} src{suffix} 0 signal 0 {gain}",f"Bsrc{suffix} src{suffix} 0 V=7.5+({gain})*v(signal)")
    # Refine the averaged waveform at every frequency; switching has its own
    # time grid. The solver selector is converted to physical units below.
    t,w=waveform(av,hz,1/(hz*(2400 if step_ns in (0,5) else 1200)),("signal","tip","fx_return"))
    record=dict(assembly=name,Hz=hz,receiver_corner=side,step_ns=step_ns,added_pF=extra_pf,
                averaged=levels(t,w["fx_return"],hz),tip=levels(t,w["tip"],hz),
                command=levels(t,w["signal"]*10,hz),averaged_deck=fixture_hash(av))
    if hz!=20000:return record
    centers=np.arange(CARRIER_US/2,STOP_US,CARRIER_US)
    command=10*np.interp(centers*1e-6,t,w["signal"])
    for suffix,sign in (("p",1),("n",-1)):
        deck=change(deck,f"Esrc{suffix} src{suffix} 0 signal 0 {5*sign}",pwl("Vsrc"+suffix,"src"+suffix,switching_leg(command,sign)))
    for suffix in ("","B20"):
        gate=f"Vctl13{suffix} cmd13{suffix} island13{suffix}"
        setting=" -18.55" if side=="high" else f" -15.75\nRextra415{suffix} plus18{suffix} island13{suffix} 675000"
        deck=change(deck,gate+" -18",gate+setting)
        old=f"Cisol13{suffix} island13{suffix} 0 6p"
        if extra_pf:deck=change(deck,old,old+f"\nCready441{suffix} island13{suffix} 0 {extra_pf}p")
    ts,w=waveform(deck,hz,step_ns*1e-9,("signal","fx_return"))
    # A new run must reproduce its source waveform before accepting JR1.
    err=max(abs(10*np.interp(centers*1e-6,ts,w["signal"])-command))
    assert err<.001,(name,err)
    record.update(switched=levels(ts,w["fx_return"],hz),command_replay_error_V=float(err),
                  switched_deck=fixture_hash(deck))
    return record


def main(files,cache):
    screen=SIM/"return-filter-parts.json"
    search=json.loads(screen.read_bytes())
    models=model_paths(files)
    rows=search["rows"]
    ordinary=next(r for r in rows if r["cap_pF"]==[91,0] and r["grade"]=="ordinary")
    # Favor a catalog tolerance over measuring every installed capacitor.
    ranked=sorted(rows,key=lambda r:(r["minimum_margin_V"]>=0,{"ordinary":2,"precision":1,"measured":0}[r["grade"]] if r["minimum_margin_V"]>=0 else 0,r["minimum_margin_V"]),reverse=True)
    best=ranked[0]
    jobs=[]
    def add(row,label,idx,k,side,steps,pfs):
        corner=next(c for c in row["corners"] if c["index"]==idx)
        jobs.extend((models,label,corner["values"],TONES[k],side,step,pf) for step in steps for pf in pfs)
    for k in range(3):
        for side,ids in (("low","low_indices"),("high","high_indices")):
            add(best,"candidate",best[ids][k],k,side,(5,10) if k==2 else (0,10),(0,3) if k==2 else (0,))
    for side,ids in (("low","low_indices"),("high","high_indices")):
        add(ordinary,"ordinary 91 pF",ordinary[ids][2],2,side,(5,),(0,))
    unchanged=nominal_parts(assemble(models,91),(91,0))
    jobs.append((models,"CB-429 control",unchanged,20000,"low",5,3))
    signature=sha256((Path(__file__).read_bytes()+screen.read_bytes())).hexdigest()
    cache.mkdir(parents=True,exist_ok=True)
    trials=[]
    with ProcessPoolExecutor(max_workers=5) as pool:
        pending={}
        for job in jobs:
            key=sha256(json.dumps([signature,*job[1:]],sort_keys=True).encode()).hexdigest()
            saved=cache/(key+".json")
            if saved.exists():
                trials.append(json.loads(saved.read_bytes()))
            else:pending[pool.submit(test,job)]=saved
        for f in as_completed(pending):
            r=f.result()
            raw=json.dumps(r,allow_nan=False)
            temp=pending[f].with_suffix(".tmp")
            temp.write_text(raw);temp.replace(pending[f])
            trials.append(r)
            print(r["assembly"],r["Hz"],r["receiver_corner"],r["step_ns"],r["added_pF"],round((r.get("switched") or r["averaged"])["fundamental_Vpk"],3),flush=True)
    trials.sort(key=lambda r:(r["assembly"],r["Hz"],r["receiver_corner"],r["added_pF"],r["step_ns"]))
    previous=SIM/"return-ready-capacitance.json"
    anchor=next(r for r in json.loads(previous.read_bytes())["rows"] if r["added_pF_per_island"]==3 and r["max_step_ns"]==5)
    control=next(r for r in trials if r["assembly"]=="CB-429 control")
    diff=abs(control["switched"]["fundamental_Vpk"]-anchor["fundamental_Vpk"]["fx_return"])
    assert diff<.001,diff
    for r in trials:
        lo,hi=search["target_Vpk"][str(r["Hz"])]
        v=(r.get("switched") or r["averaged"])["fundamental_Vpk"]
        selector = r.pop("step_ns")
        steps_per_cycle = 2400 if selector in (0, 5) else 1200
        r.update(averaged_max_step_ns=1e9 / (r["Hz"] * steps_per_cycle),
                 switched_max_step_ns=selector if r["Hz"] == 20000 else None,
                 target_Vpk=[lo, hi], margin_V=min(v-lo, hi-v), in_range=bool(lo<=v<=hi))
    deps=[Path(__file__),screen,previous,Path(__file__).with_name("screen_return_filter_parts.py"),Path(__file__).with_name("check_return_pedal_pwm.py")]
    result=dict(checkpoint="CB-441",hardware_verified=False,candidate_cap_pF=best["cap_pF"],candidate_grade=best["grade"],
                control_difference_V=diff,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in deps},
                rows=trials,scope="1.35 V peak through 100 ohms, 18 cycles, nominal Hammond model. Direct averaged JR1 at 20 Hz/1 kHz; sampled 400 kHz centered PWM at 20 kHz. The two end values at each frequency come from distinct assemblies. 0/3 pF added to each 6 pF floating node at 20 kHz.")
    (SIM/"return-filter-fitted.json").write_text(json.dumps(result,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("models",nargs=3);p.add_argument("--cache",required=True,type=Path)
    options=p.parse_args()
    main(options.models,options.cache)
