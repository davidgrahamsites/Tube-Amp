"""CB-458. Drive the clean and drive preamps through the normalled J4 effects return."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
import os
import inspect
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_normal_signal_chain import BOARD, build, loop
from check_return_bridge_gain_trim import set_gain
from check_return_bridge_waveform import SIM, change, sp
from check_return_equalizer_trim import assemble
from check_return_swing_budget import channel_section
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import apply_parts, model_paths

TONE = 1000
NODES = ("external_send", "jack_normal", "jack_tip", "low", "fx_return", "mix_out", "speaker")


def line(deck, prefix):
    found, = (row for row in deck.splitlines() if row.startswith(prefix))
    return found


def coupled(files, xml, channel, monitor, variant, volume=1):
    # build() obtains U900, both K2 poles, J3/J4 nets and U901 from the actual Main netlist.
    native = build([*files[:2], xml, channel, 100, volume, TONE, 192])
    if variant is None:
        result = change(native, "RBLEED port 0 1meg", "RBLEED port 0 680k")
    else:
        idx, db, leg = variant
        archive = json.loads((SIM / "return-filter-parts.json").read_text())
        fitted, = (r for r in archive["rows"] if r["grade"] == "measured" and r["cap_pF"] == [91,2.2])
        parts, = (r["values"] for r in fitted["corners"] if r["index"] == idx)
        deck = set_gain(apply_parts(assemble(model_paths(files),91),parts),leg,db)
        for tag in ("VSOURCE ", "RK1A ", "RK1B ", "RV3A ", "RV3B ", "RV8A ", "RV8B "):
            deck = change(deck, line(deck,tag), line(native,tag))
        for tag in ("RK2 ","RBUF_IN ","EBUF ","VINPUT ","Rpedal ","Rpull ","Rstop ","Clead ",
                    "XLOW ","RLOW1 ","RLOW2 ","R43 "):
            deck = change(deck, line(deck,tag), "* Native normalled circuit below owns " + tag.strip())
        start = native.index("Cloop_901 pos15 0 100n")
        loop_net = native[start:]
        r909 = line(loop_net,"Rloop_909 ")
        assert r909.split()[-1] == "10k"
        loop_net = change(loop_net,r909,r909.rsplit(" ",1)[0]+f" {leg:.14g}")
        result = change(deck,".end",loop_net.rstrip())
    # The empty J4 socket has no external return cable. Leave closed J4 contact in circuit.
    result = change(result, "Creturn jack_tip 0 500p", "* No external return cable on J4")
    if not monitor:
        result = change(result, "Rsend_load external_send 0 10k", "* J3 empty")
        result = change(result, "Csend_load external_send 0 2n", "* No external send cable")
    assert result.count("Rjack_normal jack_normal jack_tip .05") == 1
    assert result.count("Xloop_U901_0 ") == 1
    assert result.count("Rloop_43 ") == 1
    return result


def sample(deck, steps, cycles):
    nodes = (*NODES,"clean_out","dirty_out")
    sp.load(deck)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save " + " ".join(f"v({n})" for n in nodes))
        dt, stop = 1/(TONE*steps), cycles/TONE
        sp.cmd(f"tran {dt:.12g} {stop:.12g} {stop-21/TONE:.12g} {dt:.12g}")
        t=np.asarray(sp.vector("time"))
        if not len(t) or t[-1] < stop-1e-9:
            raise RuntimeError(f"Stopped at {t[-1] if len(t) else 0}: {sp.logs[-3:]}")
        phase=np.arange(5120) / 512
        grid=(cycles-10 + phase)/TONE
        result={}
        for node in nodes:
            v=np.asarray(sp.vector(f"v({node})"))
            y=np.interp(grid,t,v)
            f=2*np.fft.rfft(y-y.mean())/len(y)
            prior=np.interp(grid-10/TONE,t,v)
            result[node]={"fundamental_Vpk":float(abs(f[10])),"mean_V":float(y.mean()),
                          "min_max_V":[float(y.min()),float(y.max())],
                          "harmonics_2_to_10_pct":float(100*np.linalg.norm(f[20:101:10])/abs(f[10])) if abs(f[10])>1e-9 else None,
                          "change_from_prior_10_cycles_V":float(max(abs(y-prior)))}
        return result
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def run_case(job, cached_only=False):
    files,xml,channel,monitor,name,variant,steps,cycles,cache,*setting=job
    volume=setting[0] if setting else 1
    deck=coupled(files,xml,channel,monitor,variant,volume)
    circuit_hash=fixture_hash(deck)
    key=sha256((circuit_hash+str((steps,cycles))+inspect.getsource(sample)).encode()).hexdigest()
    path=Path(cache)/(key+".json") if cache else None
    if path and path.exists():
        return json.loads(path.read_text())
    if cached_only:
        return None
    print(f"PID {os.getpid()} · {name} · {channel} · volume {volume:g} · "
          f"J3 {'10k + 2nF' if monitor else 'empty'} · {cycles} cycles · {steps} steps/cycle",flush=True)
    results=sample(deck,steps,cycles)
    row=dict(channel=channel,volume_fraction=volume,J3_monitor=monitor,return_design=name,steps_per_cycle=steps,cycles=cycles,
             deck_sha256=circuit_hash,nodes=results)
    if path:
        path.write_text(json.dumps(row,allow_nan=False))
    return row


def drive_history(files, xml):
    # With the preamp supplies fixed, the earlier CB-213 split retains the two tube
    # preamps, both relay poles and U901, and gives U901 the documented 48k load.
    deck=channel_section(coupled(files,xml,"dirty",False,None))
    sp.load(deck)
    try:
        nodes=("dirty_out","external_send","jack_tip","low")
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save "+" ".join(f"v({n})" for n in nodes))
        dt=1/(TONE*256)
        sp.cmd(f"tran {dt:.12g} .320 0 {dt:.12g}")
        t=np.asarray(sp.vector("time"))
        assert len(t) and t[-1]>=.320-1e-10
        windows={}
        for end in (48,96,160,240,320):
            phase=np.arange(5120)/512
            grid=(end-10+phase)/TONE
            windows[end]={}
            for n in nodes:
                wave=np.asarray(sp.vector("v("+n+")"))
                current=np.interp(grid,t,wave)
                prior=np.interp(grid-10/TONE,t,wave)
                fundamental=abs(2*np.mean(current*np.exp(-2j*np.pi*phase)))
                windows[end][n]=dict(fundamental_Vpk=float(fundamental), min_max_V=[float(current.min()),float(current.max())],
                                    change_from_prior_10_cycles_V=float(max(abs(current-prior))))
        return dict(deck_sha256=fixture_hash(deck),max_step_us=dt*1e6,load_at_U901_ohm=48000,windows=windows)
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def compare(rows):
    def pair(a, b):
        return {n:float(20*np.log10(a["nodes"][n]["fundamental_Vpk"]/b["nodes"][n]["fundamental_Vpk"]))
                for n in NODES}
    matched={(r["channel"],r["volume_fraction"],r["J3_monitor"],r["return_design"],r["steps_per_cycle"]):r
             for r in rows}
    assert len(matched)==len(rows)<=18
    output=[]
    for (ch,vol,monitor,driver,steps),row in matched.items():
        comparisons={}
        if driver!="original_PA340" and (ch,vol,monitor,"original_PA340",steps) in matched:
            comparisons["vs_original_same_controls_dB"]=pair(row,matched[ch,vol,monitor,"original_PA340",steps])
        if monitor and (ch,vol,False,driver,steps) in matched:
            comparisons["vs_empty_J3_dB"]=pair(row,matched[ch,vol,False,driver,steps])
        if comparisons:
            output.append(dict(channel=ch,volume_fraction=vol,J3_monitor=monitor,return_design=driver,
                               steps_per_cycle=steps,**comparisons))
    return output


def main(files,cache,cached_only=False):
    if cached_only and not cache:
        raise ValueError("Use --cache with --cached-only")
    calibration = json.loads((SIM/"return-bridge-gain-trim.json").read_text())
    active=[r for r in calibration["runs"] if r["reverb"]=="active"]
    settings={"original_PA340":None}
    for name,r in (("bridge_19dB",min(active,key=lambda r:r["ground_leg_ohm"])),
                   ("bridge_21dB",max(active,key=lambda r:r["ground_leg_ohm"]))):
        settings[name]=(r["component_pattern"],r["bridge_db"],r["ground_leg_ohm"])
    if cache:
        Path(cache).mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/"main.xml")
        subprocess.run([loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(BOARD)],check=True,
                       capture_output=True,text=True)
        route=loop.circuit(xml)["expected"]
        history_input=fixture_hash(channel_section(coupled(files,xml,"dirty",False,None)))
        history_key=sha256((history_input+inspect.getsource(drive_history)).encode()).hexdigest()
        history_path=Path(cache)/("history-"+history_key+".json") if cache else None
        if history_path and history_path.exists():
            history=json.loads(history_path.read_text())
        elif cached_only:
            raise FileNotFoundError("Missing cached 320-cycle preamp comparison")
        else:
            history=drive_history(files,xml)
            if history_path:
                history_path.write_text(json.dumps(history,allow_nan=False))
        assert history["deck_sha256"]==history_input
        jobs=[(files,xml,ch,m,n,v,192,96,cache) for ch in ("clean","dirty") for m in (False,True)
              for n,v in settings.items()]
        jobs += [(files,xml,ch,False,n,v,192,48,cache,.02)
                 for ch in ("clean","dirty") for n,v in settings.items()]
        rows=[]
        with ProcessPoolExecutor(max_workers=4,max_tasks_per_child=1) as pool:
            for task in as_completed([pool.submit(run_case,j,cached_only) for j in jobs]):
                row=task.result()
                if row is None:
                    continue
                rows.append(row)
                if not cached_only:
                    save_result(files,settings,route,history,rows)
                print(row["channel"],row["J3_monitor"],row["return_design"],row["cycles"],flush=True)
    if not cached_only:
        assert len(rows)==18
    save_result(files,settings,route,history,rows)


def save_result(files,settings,route,history,rows):
    history=dict(history, temperature_C=27,
                 load_description="Historical CB-213 default ngspice temperature and 48 kOhm resistive load on U901; complete 85 C runs use their actual return circuit.")
    rows.sort(key=lambda r:(r["channel"],r["volume_fraction"],r["J3_monitor"],r["return_design"],r["cycles"]))
    planned={(ch,v,m,d) for ch in ("clean","dirty") for v,m in ((1,False),(1,True),(.02,False)) for d in settings}
    solved={(r["channel"],r["volume_fraction"],r["J3_monitor"],r["return_design"]) for r in rows}
    assert solved<=planned and len(solved)==len(rows)
    remaining=[dict(channel=ch,volume_fraction=v,J3_monitor=m,return_design=d) for ch,v,m,d in sorted(planned-solved)]
    result={"checkpoint":"CB-458","hardware_verified":False,"complete":not remaining,"completed_cases":len(solved),
            "intended_cases":len(planned),"unfinished_cases":remaining,"source_mVpk":100,"frequency_Hz":TONE,
            "monitor_load_ohm":10000,"monitor_cable_pF":2000,"channel_volume_fractions":[.02,1],
            "measurement":{"solver":"KiCad ngspice shared library","final_time_tolerance_s":1e-9,
                           "fundamental_window_cycles":10,"previous_window_cycles":10,
                           "method":"Reject a run unless its final saved time reaches cycles / frequency within the stated tolerance."},
            "J4_external_cable_pF":0,"closed_J4_normal_ohm":.05,"closed_K2_ohm":.05,"open_K2_capacitance_pF":5,
            "settings":settings,"comparisons":compare(rows),"drive_channel_settling":history,"Main_netlist_jack_membership":{k:route[k] for k in ("PEDAL_SEND","PEDAL_NORMAL","PEDAL_RETURN")},
            "scope":"Complete two-channel preamps, native selected send/normal and gain stage, loaded mixer, phase inverter and EL34s, fixed supply voltages and 8-ohm speaker resistor. Empty or monitored SEND, no pedal in RETURN. 1 kHz only, stable contacts. Averaged 15 V bridge and nominal linear winding.",
            "source_sha256":{p.name:sha256(p.read_bytes()).hexdigest() for p in
                (Path(__file__),BOARD,SIM/"return-bridge-gain-trim.json",SIM/"return-filter-parts.json",
                 Path(__file__).with_name("check_normal_signal_chain.py"),Path(__file__).with_name("check_return_bridge_gain_trim.py"),
                 BOARD.parent.parent/"main-sheets"/"main_pedal_loop.kicad_sch",
                 BOARD.parent.parent/"main-sheets"/"main_06.kicad_sch",Path(loop.__file__),Path(sp.__file__),
                 Path(sp.lib._name),*map(Path,files))},"runs":rows}
    p=SIM/"normalled-return-gain.json"
    temp=p.with_suffix(".tmp")
    temp.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    temp.replace(p)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("models",nargs=3)
    cli.add_argument("--cache",type=Path)
    cli.add_argument("--cached-only",action="store_true",help="Rebuild the receipt using the available complete case records")
    args=cli.parse_args()
    main(args.models,args.cache,args.cached_only)
