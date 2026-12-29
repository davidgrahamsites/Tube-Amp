"""CB-436. Test a bias-supply fault with the warm, quiet six-valve amplifier."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_fast_cathode_trip import limits
from check_hot_rated_protection import SIM, baseline, candidate, driven_deck, replay_winding
from check_loaded_trip_response import rc_voltage
from check_output_copper_drive import SP
from check_output_shutdown import DELAY, rolling
from check_winding_sensor_margin import ADC_FS, PHASE_SKEW, RATE, SHUNT, adc_samples, detectors

FAULT = .8
END = 2.40
GRID = 20e-6
RESULT = SIM / "output-bias-loss.json"
NODES = ("bias_grid", "bias_raw", "b_main", "screen_limited", "htct", "heater",
         "sense_a", "sense_b", "el34_ga", "el34_gb", "el34_sa", "el34_sb",
         "k_a", "k_b", "ot_pa", "ot_pb", "pa_w", "pb_w")


def first(t, wave, threshold):
    indices = np.flatnonzero((t >= FAULT) & (wave >= threshold))
    return float(t[indices[0]]) if len(indices) else None


def fault_deck(deck, fault, command):
    switches = {"D7 short": "bias_raw bias_k", "C28 short": "bias_raw 0", "R40 open": "tap_feed bias_tap"}
    extra = ""
    if fault in switches:
        start, stop = (1, 0) if fault == "R40 open" else (0, 1)
        if fault == "R40 open":
            assert deck.count("R40 bias_tap bias_k 1k") == 1
            deck = deck.replace("R40 bias_tap bias_k 1k", "R40 tap_feed bias_k 1k")
        extra += (f"Vfault trigger 0 PWL(0 {start} {FAULT} {start} {FAULT+1e-6} {stop})\n"
                  f"Sfault {switches[fault]} trigger 0 loss\n.model loss SW(Ron=.1 Roff=1e12 Vt=.5 Vh=.01)\n")
    if command is not None:
        # Same nominal 20 ms primary contact action as CB-252. No input drive.
        opening = command+DELAY
        assert deck.count("Rprimary line core ") == 1
        deck = deck.replace("Rprimary line core ", "Rprimary contact core ")
        extra += (f"Vpermit permit 0 PWL(0 1 {opening} 1 {opening+1e-6} 0)\n"
                  "Sprimary line contact permit 0 open_primary\n.model open_primary SW(Ron=.001 Roff=1e9 Vt=.5 Vh=.05)\n")
    return deck.replace(".end\n", extra+".end\n")


def detect(t, waves, hz):
    early, late = limits(16500.)
    tube_cases = []
    for tau in (.022*.891, .022*1.111):
        amp = np.maximum.reduce([rc_voltage(waves["sense_"+side],GRID,tau) for side in ("a","b")])
        tube_cases.append(dict(tau_s=tau, peak_A=float(amp[t >= FAULT].max()),
                               early_s=first(t,amp,early), late_s=first(t,amp,late)))
    winding_cases = []
    for phase, (samples,ct,heater) in enumerate(adc_samples(t,waves["htct"],waves["heater"]/12)):
        amp = abs(ct)/SHUNT
        offset = (.000100+ADC_FS/(2*(2**23-1)))/SHUNT
        for skew in (-PHASE_SKEW,0.,PHASE_SKEW):
            sign = np.interp(samples-skew,samples,heater)>=0
            item = dict(phase=phase,skew_s=skew)
            for key,sensed in (("low",np.maximum(0,amp*.98-offset)),("high",amp*1.02+offset)):
                ft,fast,st,slow=detectors((sensed*sign,sensed*~sign),samples,hz,False)
                events=[x for x in (first(ft,fast,.450),first(st,slow,.275)) if x is not None]
                item[key]=dict(command_s=min(events) if events else None,
                               fast_peak_A=float(max(fast[ft>=FAULT])),slow_peak_A=float(max(slow[st>=FAULT])))
            winding_cases.append(item)
    latest=[]
    for w in winding_cases:
        for tube in tube_cases:
            events=[e for e in (w["low"]["command_s"],tube["late_s"]) if e is not None]
            latest.append(min(events) if events else None)
    return dict(tube=tube_cases, winding=winding_cases, tube_threshold_A=[early,late],
                latest_command_s=max(latest) if all(v is not None for v in latest) else None)


class IncompleteTransient(RuntimeError):
    """The solver returned fewer samples than the requested observation window."""


def run(base, rp, screen, mains, fault, step, command=None):
    duration = max(END, command + DELAY + 1.50) if command is not None else END
    deck = fault_deck(base,fault,command)
    SP.load(deck)
    SP.cmd("option itl4=300")
    SP.cmd("save "+" ".join("v("+n+")" for n in NODES)+" i(vline)")
    SP.cmd(f"tran {step} {duration} 0 {step}")
    t=np.asarray(SP.vector("time"))
    if t.size <= 100 or t[-1] < duration - 1e-8:
        stop = float(t[-1]) if t.size else None
        message = f"{mains} V, {fault}, stopped at {stop} s. {SP.logs[-3:]}"
        SP.cmd("destroy all")
        raise IncompleteTransient(message)
    grid=GRID*np.arange(round(duration/GRID)+1)
    w={n:np.interp(grid,t,SP.vector("v("+n+")")) for n in NODES}
    line=np.interp(grid,t,SP.vector("i(vline)")); SP.cmd("destroy all")
    assert all(np.isfinite(q).all() for q in (*w.values(),line))
    hz=60 if mains<150 else 50
    detect_result=detect(grid,w,hz) if command is None else None
    block=round(.10/GRID)
    means_t=grid[block-1:]
    summary={}
    traces={}
    time=FAULT+.01*np.arange(1+int((duration-FAULT)*100+1e-7))
    for side in ("a","b"):
        k=w["k_"+side]
        pa=w["ot_p"+side]
        sa=w["el34_s"+side]
        plate=(w["p"+side+"_w"]-pa)/rp*(pa-k)
        screen_power=(w["screen_limited"]-sa)/screen*(sa-k)
        for name,signal in (("plate_"+side,plate),("screen_"+side,screen_power)):
            mean=rolling(signal,block)
            summary[name]=dict(prefault_100ms_W=float(mean[np.searchsorted(means_t,FAULT)-1]),
                               maximum_100ms_W=float(mean[means_t>=FAULT].max()),
                               final_100ms_W=float(mean[-1]),
                               first_over_s=first(means_t,mean,25. if name.startswith("plate") else 8.))
            excess=means_t[(means_t>=FAULT)&(mean>(25. if name.startswith("plate") else 8.))]
            summary[name]["last_over_s"]=float(excess[-1]) if len(excess) else None
            traces[name]=np.interp(time,means_t,mean).tolist()
    final=grid>duration-.1
    traces.update(time_after_fault_ms=(1000*(time-FAULT)).tolist(),
                  bias_V=np.interp(time,grid,w["bias_grid"]).tolist(),
                  rail_V=np.interp(time,grid,w["b_main"]).tolist())
    prefault=(grid>FAULT-.1)&(grid<FAULT)
    return dict(fault=fault,mains_V=mains,Hz=hz,step_us=step*1e6,points=int(t.size),
                deck_sha256=sha256(deck.encode()).hexdigest(),base_sha256=sha256(base.encode()).hexdigest(),
                duration_s=duration,fault_at_s=FAULT,forced_command_s=command,detectors=detect_result,tubes=summary,
                prefault_bias_range_V=[float(w["bias_grid"][prefault].min()),float(w["bias_grid"][prefault].max())],
                final_bias_range_V=[float(w["bias_grid"][final].min()),float(w["bias_grid"][final].max())],
                first_bias_above_minus30_s=first(grid,w["bias_grid"],-30),final_rail_V=float(w["b_main"][final].mean()),
                final_primary_rms_A=float(np.sqrt(np.mean(line[final]**2))),trace=traces)


def task(job, models, xml, originals, winding, cache, analysis_digest):
    mains, fault, step, command=job
    original=originals[mains]
    def probe(deck,end,factor,rp,r4,r8):
        base=driven_deck(candidate(deck,winding),0)
        key = sha256((analysis_digest + base + repr(job)).encode()).hexdigest()
        saved = Path(cache) / (key + ".json")
        if saved.exists():
            return json.loads(saved.read_text())
        failed = []
        for maximum in (step, step/2, step/4):
            try:
                result = run(base,rp,original["params"]["screen_feeds_ohm"][0],mains,fault,maximum,command)
            except IncompleteTransient as error:
                failed.append({"step_us": maximum*1e6, "reason": str(error)})
                print("retry", mains, fault, maximum, str(error), flush=True)
                continue
            result.update(requested_step_us=step*1e6, incomplete_attempts=failed)
            with TemporaryDirectory(dir=cache) as temp:
                path = Path(temp)/"result.json"
                path.write_text(json.dumps(result, allow_nan=False))
                path.replace(saved)
            return result
        raise IncompleteTransient(failed)
    return replay_winding(original,"hot_copper",models,xml,probe)["trace"]


def main(models, resume_dir=None, workers=4):
    source=SIM/"preamp-winding-restart.json"
    magnetics=SIM/"hot-rated-protection.json"
    originals={round(r["mains_V"]): r for r in json.loads(source.read_text())["rows"] if r["params"]["preload_ohm"]==96900}
    winding=json.loads(magnetics.read_text())["winding"]
    dependencies = [source, magnetics, Path(__file__), *(Path(__file__).with_name(name) for name in (
        "check_loaded_trip_response.py","check_output_shutdown.py","check_winding_sensor_margin.py",
        "check_fast_cathode_trip.py","check_output_copper_drive.py","check_hot_rated_protection.py")),
        *(Path(m) for m in models)]
    hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in dependencies}
    analysis_digest = sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    with TemporaryDirectory() as temp, ProcessPoolExecutor(max_workers=workers) as pool:
        cache = resume_dir or Path(temp)/"cases"
        Path(cache).mkdir(parents=True,exist_ok=True)
        xml=str(Path(temp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml",
                        "-o",xml,str(baseline.amp.BOARD)],check=True)
        solve=partial(task,models=models,xml=xml,originals=originals,winding=winding,cache=cache,analysis_digest=analysis_digest)
        voltages=(108,120,132,198,220,242)
        faults=("healthy","C28 short","D7 short","R40 open")
        jobs=[(v,f,10e-6,None) for v in voltages for f in faults]
        outputs=[]
        for row in pool.map(solve,jobs):
            outputs.append(row)
            print("fault",row["mains_V"],row["fault"],row["detectors"]["latest_command_s"],
                  round(row["tubes"]["plate_a"]["final_100ms_W"],3),flush=True)
        actions=[]
        for row in outputs:
            if row["fault"]=="healthy":
                assert row["detectors"]["latest_command_s"] is None
                assert row["first_bias_above_minus30_s"] is None
                continue
            for origin,command in (("existing current trip",row["detectors"]["latest_command_s"]),
                                   ("ideal direct bias at −30 V",row["first_bias_above_minus30_s"])):
                if command is not None:
                    actions.append((row["mains_V"],row["fault"],20e-6,command,origin))
        closed=[]
        for a,row in zip(actions,pool.map(solve,[a[:4] for a in actions])):
            row["command_source"]=a[4]
            assert row["duration_s"]-row["forced_command_s"]-DELAY>=1.4999
            assert row["final_primary_rms_A"]<1e-5
            closed.append(row)
            print("shutdown",a[0],a[1],a[4],
                  round(row["tubes"]["plate_a"]["maximum_100ms_W"],3),flush=True)
        # Repeat all three faults at both limiting mains positions with half
        # the open-loop step. Compare event timing as well as tube dissipation.
        refine_jobs=[(v,f,5e-6,None) for v in (198,242) for f in faults]
        refinements=list(pool.map(solve,refine_jobs))
        # Repeat the worst shutdown heating for each command origin.
        closed_refinements=[]
        for origin in ("existing current trip","ideal direct bias at −30 V"):
            subset=[r for r in closed if r["command_source"]==origin]
            worst=max(subset,key=lambda r:max(r["tubes"]["plate_"+s]["maximum_100ms_W"] for s in "ab"))
            row=solve((worst["mains_V"],worst["fault"],10e-6,worst["forced_command_s"]))
            row["command_source"]=origin
            closed_refinements.append(row)
    record=dict(checkpoint="CB-436",hardware_verified=False,open=outputs,closed=closed,refinements=refinements,closed_refinements=closed_refinements,
                source_sha256=hashes,
                scope="Quiet input. Hot linear 1650HA, 8 Ω resistive load, 21 kΩ bias trim, 1874 Ω screen feeds, CB-368 model. Fault at 0.8 s, open-loop duration 2.4 s. Closed contact actions retain at least 1.5 s of observation after opening. Two cathode detector RC extremes, 16.5 kΩ divider, existing winding ADC two phases, three skews and calibrated error endpoints. An ideal direct bias crossing is an experimental intervention only. No cold-start arming, hardware clearing time, valve transient safe-energy limit or stored-rail qualification.")
    RESULT.write_text(json.dumps(record,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=4,metavar="MODEL",help="SiC, US1G, BAV199 and US1M vendor model files")
    parser.add_argument("--resume-dir",type=Path,help="Temporary case cache for resuming an interrupted review")
    parser.add_argument("--workers",type=int,choices=range(1,9),default=4)
    args=parser.parse_args()
    main(args.models,args.resume_dir,args.workers)
