"""Measure the fixed 93.2 pF pedal return with the real spring shunts enabled or open."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_loaded_return_mix import change, netlist
from check_return_equalizer import circuit
from check_return_equalizer_trim import assemble
from check_return_filter_fitted import CARRIER_US, levels, pwl, switching_leg, waveform
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import SIM, TONES, apply_parts, model_paths, nominal_parts

STATES = ("active", "muted")
NODES = ("tip", "fx_return", "wet_ac", "mix_out", "driver", "drivecap", "pi_g1", "speaker")


def make_base(models, state, parts):
    if parts is None:
        deck = netlist(models.sic, models.diode, 6600, 42.26, 0, 0, state, 1000)
        deck = change(deck, "RBLEED port 0 1meg", "RBLEED port 0 680k")
        original = json.loads((SIM/"return-fixed-equalizer.json").read_bytes())
        assert sha256(deck.encode()).hexdigest() == original["native_deck_sha256"][state]
        return deck
    rows = json.loads((SIM/"1608a-return-drive.json").read_bytes())["rows"]
    selected, = [r for r in rows if (r["state"], r["leakage_low_uH"], r["copper_scale"], r["magnetizing_basis"])
                 == (state, 10, 1, "from_driven_winding")]
    original = circuit(models, selected)
    deck = change(original, "Ceq1_c20 eq1_out eq1_m 82p", "Ceq1_c20 eq1_out eq1_m 91p")
    return apply_parts(deck, parts)


def signal_source(node, hz, level):
    return f"B{node} {node} 0 V={level:g}*min(time*{hz}/2,1)*sin(2*pi*{hz}*time)"


def measure_nodes(ts, data, hz):
    waves = {node:data[node] for node in ("tip","fx_return","wet_ac","mix_out","pi_g1","speaker")}
    # Sign: branch current from its source into the passive mix node.
    waves["dry_into_mix_mA"] = (data["fx_return"]-data["mix_out"])/100
    waves["wet_into_mix_mA"] = (data["wet_ac"]-data["mix_out"])/1000
    waves["tank_input_coil_mA"] = (data["driver"]-data["drivecap"])/.220
    values = {}
    phase = np.arange(8192)/8192
    for name,wave in waves.items():
        section = np.interp((17+phase)/hz,ts,wave)
        stats = levels(ts,wave,hz) if np.ptp(section)>1e-10 else None
        values[name] = dict(fundamental=0. if stats is None else stats["fundamental_Vpk"],
                            last_cycle_change=0. if stats is None else stats["last_cycle_change_V"],
                            last_cycle_min=float(np.min(section)), last_cycle_max=float(np.max(section)),
                            phase_deg=float(np.angle(np.fft.rfft(section-section.mean())[1],deg=True))
                            if np.ptp(section)>1e-10 else None)
    return values


def run_waveform(deck, hz, step, nodes):
    try:
        time, waves = waveform(deck,hz,step,nodes)
        return time, waves, deck, "default"
    except (IndexError, RuntimeError) as initial_error:
        # First change only Newton's convergence tolerance. If the switched
        # SiC model stalls on its initial edge, also refine its charge solver.
        retry = [(".options reltol=8e-5", "relative tolerance 8e-5")]
        if step == 5e-9:
            retry.extend((f".options reltol=8e-5 chgtol={charge}", f"relative tolerance 8e-5, charge tolerance {charge} C")
                         for charge in ("1e-13","2e-13"))
        errors = [repr(initial_error)]
        for option, description in retry:
            candidate = change(deck,".end",option+"\n.end")
            try:
                time, waves = waveform(candidate,hz,step,nodes)
                return time, waves, candidate, description + " after default failed"
            except (IndexError, RuntimeError) as error:
                errors.append(str(error))
        raise RuntimeError("Transient did not complete after numerical refinements: " + repr(errors))


def simulate(job):
    models, design, state, parts, hz, level, pickup, do_pwm, side, resolution = job
    nominal = make_base(models,state,parts)
    assert "R612 FX_RETURN MIX_OUT 100000.0" in nominal and "R618 WET_AC MIX_OUT 1000000.0" in nominal
    shunt = "1T" if state=="active" else ".05"
    assert all(f"{ref} {node} 0 {shunt}" in nominal for ref,node in (("RMUTE","wetmute"),("Rfinal","WET_AC")))
    stimulus=signal_source("pedal",hz,level)
    source = "VINPUT pedal 0 dc 0 ac 1 SIN(0 0.04226 1000)" if parts is None else "VINPUT pedal 0 DC 0 AC 1"
    deck = change(nominal,source,stimulus)
    if pickup:
        deck = change(deck,"VTANK tanksrc 0 DC 0 SIN(0 0.0 1000 0 0 0)",signal_source("tanksrc",hz,pickup))
    av=deck
    nodes=NODES
    if parts is not None:
        for leg,gain in (("p",5),("n",-5)):
            av=change(av,f"Esrc{leg} src{leg} 0 signal 0 {gain}",f"Bsrc{leg} src{leg} 0 V=7.5+({gain})*v(signal)")
        nodes=(*nodes,"signal")
    t,waves,av,av_solver=run_waveform(av,hz,1/(hz*resolution),nodes)
    result=dict(design=design, spring=state, frequency_Hz=hz, commanded_pedal_Vpk=level, commanded_pickup_Vpk=pickup,
                base_deck_sha256=fixture_hash(nominal), averaged_deck_sha256=fixture_hash(av),
                steps_per_cycle=resolution, averaged=measure_nodes(t,waves,hz), completed_cycles=18, averaged_solver=av_solver)
    if do_pwm:
        assert hz==20000 and parts is not None
        centers=np.arange(CARRIER_US/2,18e6/hz,CARRIER_US)
        command=10*np.interp(centers*1e-6,t,waves["signal"])
        for suffix,sign in (("p",1),("n",-1)):
            deck=change(deck,f"Esrc{suffix} src{suffix} 0 signal 0 {5*sign}",
                        pwl("Vsrc"+suffix,"src"+suffix,switching_leg(command,sign)))
        for suffix in ("","B20"):
            gate=f"Vctl13{suffix} cmd13{suffix} island13{suffix}"
            setting=" -18.55" if side=="high" else f" -15.75\nRextra415{suffix} plus18{suffix} island13{suffix} 675000"
            deck=change(deck,gate+" -18",gate+setting)
            cap=f"Cisol13{suffix} island13{suffix} 0 6p"
            deck=change(deck,cap,cap+f"\nCready441{suffix} island13{suffix} 0 3p")
        ts,sw,deck,pwm_solver=run_waveform(deck,hz,5e-9,nodes)
        mismatch = np.max(abs(10*np.interp(centers*1e-6,ts,sw["signal"])-command))
        assert mismatch < .001
        result.update(switched_deck_sha256=fixture_hash(deck),switched_solver=pwm_solver,switched=measure_nodes(ts,sw,hz),
                      command_replay_error_V=float(mismatch),carrier_Hz=400000,switched_max_step_ns=5,added_pF=3)
    return result


def main(files, cache, workers):
    models=model_paths(files)
    src=SIM/"return-filter-parts.json"
    verified=SIM/"return-filter-fitted.json"
    historical=json.loads(verified.read_bytes())["rows"]
    parts=json.loads(src.read_bytes())
    choice,=[r for r in parts["rows"] if r["grade"]=="measured" and r["cap_pF"]==[91,2.2]]
    values={r["index"]:r["values"] for r in choice["corners"]}
    nominal=nominal_parts(assemble(models,91),(91,2.2))
    jobs=[]
    for state in STATES:
        for hz in (5000,10000):
            for level in (.5,1.35):
                for name,installed in (("native",None),("nominal",nominal)):
                    jobs.append((models,name,state,installed,hz,level,0,False,None,1200))
            for index,installed in values.items():
                jobs.append((models,str(index),state,installed,hz,.5,0,False,None,1200))
        for name,installed in (("native",None),("nominal",nominal)):
            for level,pickup in ((.5,0),(0,.010),(.5,.010)):
                jobs.append((models,name,state,installed,1000,level,pickup,False,None,1200))
        for i,hz in enumerate(TONES):
            jobs.append((models,"native",state,None,hz,1.35,0,False,None,2400))
            for side,indices in (("low",choice["low_indices"]),("high",choice["high_indices"])):
                idx=indices[i]
                jobs.append((models,str(idx),state,values[idx],hz,1.35,0,hz==20000,side,2400))
    for state in STATES:
        for name,installed in (("native",None),("nominal",nominal)):
            jobs.append((models,name,state,installed,10000,1.35,0,False,None,2400))
    capture=[]
    failures=[]
    cache.mkdir(parents=True, exist_ok=True)
    # A fresh simulator for each operating point also prevents one failed model
    # initialization from contaminating other spring positions.
    inputs = [Path(__file__),src,verified,SIM/"1608a-return-drive.json",SIM/"return-fixed-equalizer.json",
              Path(__file__).with_name("check_return_filter_fitted.py"), *map(Path,files)]
    signature = sha256(b"".join(sha256(p.read_bytes()).digest() for p in inputs)).hexdigest()
    with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as executor:
        pending={}
        for job in jobs:
            key = sha256(json.dumps([signature,*job[1:]],sort_keys=True).encode()).hexdigest()
            saved = cache/(key+".json")
            if saved.exists():
                capture.append(json.loads(saved.read_text()))
            else:
                pending[executor.submit(simulate,job)] = (saved,job)
        for finished in as_completed(pending):
            saved,job = pending[finished]
            try:
                row=finished.result()
            except Exception as exc:
                label = (job[1],job[2],*job[4:])
                failures.append((label,str(exc)))
                print("INCOMPLETE",label,repr(exc),flush=True)
                continue
            temp = saved.with_suffix(".partial")
            temp.write_text(json.dumps(row,allow_nan=False)+"\n")
            temp.replace(saved)
            capture.append(row)
            print(row["design"],row["spring"],row["frequency_Hz"],row["commanded_pedal_Vpk"],
                  round((row.get("switched") or row["averaged"])["fx_return"]["fundamental"],5),flush=True)
    capture.sort(key=lambda r:(r["frequency_Hz"],r["commanded_pedal_Vpk"],r["commanded_pickup_Vpk"],
                              r["spring"],r["design"],r["steps_per_cycle"]))
    for i,hz in enumerate(TONES):
        for side,indices in (("low",choice["low_indices"]),("high",choice["high_indices"])):
            archived,=[r for r in historical if r["assembly"]=="candidate" and r["Hz"]==hz
                       and r["receiver_corner"]==side and r["added_pF"]==(3 if hz==20000 else 0)
                       and (r["averaged_max_step_ns"]*hz*2400/1e9-1)**2 < 1e-12]
            actual,=[r for r in capture if r["design"]==str(indices[i]) and r["spring"]=="active"
                     and r["frequency_Hz"]==hz and r["commanded_pedal_Vpk"]==1.35]
            assert actual["averaged_deck_sha256"]==archived["averaged_deck"]
            assert abs(actual["averaged"]["fx_return"]["fundamental"]-archived["averaged"]["fundamental_Vpk"])<.001
            if hz==20000:
                assert actual["switched_deck_sha256"]==archived["switched_deck"]
                assert abs(actual["switched"]["fx_return"]["fundamental"]-archived["switched"]["fundamental_Vpk"])<.001
    for case in capture:
        if case["design"]=="native":continue
        matching=[r for r in capture if r["design"]=="native" and all(r[k]==case[k] for k in
                  ("spring","frequency_Hz","commanded_pedal_Vpk","commanded_pickup_Vpk","steps_per_cycle"))]
        assert len(matching)==1
        ctrl=matching[0]["averaged"]
        heard=case.get("switched") or case["averaged"]
        case["relative_to_same_state_native_dB"]={n:20*np.log10(heard[n]["fundamental"]/ctrl[n]["fundamental"])
            for n in NODES if n in heard and min(heard[n]["fundamental"],ctrl[n]["fundamental"])>1e-6}
        if case["frequency_Hz"] in TONES and case["commanded_pedal_Vpk"]==1.35:
            low,high=parts["target_Vpk"][str(case["frequency_Hz"])]
            value=heard["fx_return"]["fundamental"]
            case["strong_target_Vpk"]=[low,high]
            case["strong_margin_V"]=min(value-low,high-value)
    sources=[src,verified,SIM/"return-fixed-equalizer.json",SIM/"1608a-return-drive.json",Path(__file__),
             Path(__file__).with_name("check_return_filter_fitted.py")]
    result=dict(checkpoint="CB-447", complete=len(capture)==len(jobs), intended_case_count=len(jobs),
        incomplete_cases=failures, hardware_verified=False, source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
        source_ohm=100,nominal_feedback_cap_pF=93.2,high_frequency_receiver_extra_pF=3,
        signal_units="Fundamentals and preceding-cycle changes are V, except for the three explicit mA channels. "
        "Minimum and maximum are absolute node potentials or signed branch currents, inclusive of DC.",
        scope="Both spring states leave the native dry R612 and wet R618 mixer resistors in place. Disabled closes "
        "both the wetmute and WET_AC 50 milliohm shunts. No acoustic model connects tank input and pickup. "
        "The independent 10 mV pickup tone supplies the wet reference. All sources ramp over two cycles. "
        "Terminal voltages are sampled on cycle 18. The original tube-loaded circuit, 6.6 kOhm output primary and "
        "8 ohm resistive speaker are modeled. Temperature, winding, amplifier and tank are model assumptions.",
        bridge="Averaged differential class-D model for moderate and strong tests; active anchor deck hashes and "
        "JR1 values reproduce CB-441. At 20 kHz use its centered 400 kHz PWM, 5 ns step, 3 pF extra per "
        "floating receiver node and historical strong/weak receiver conditions in each spring state.",
        measured_parts="The six CB-441 installed value sets are the opposing strong-output endpoints at 20 Hz, "
        "1 kHz and 20 kHz. The 5/10 kHz comparisons use all six at 0.5 V peak, plus the nominal component values at "
        "0.5 and 1.35 V peak. They do not assign population limits to untested assemblies.",
        rows=capture)
    target=SIM/"return-spring-level.json"
    tmp=target.with_suffix(".tmp");tmp.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n");tmp.replace(target)
    if failures:
        raise RuntimeError(failures)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("models",nargs=3)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--workers",type=int,default=4)
    args=parser.parse_args()
    main(args.models,args.cache,args.workers)
