"""CB-458. Replay the loaded 21 dB bridge input at its one-way control connection."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_1608a_return_drive import hammond_bridge
from check_normalled_return_gain import BOARD, SIM, TONE, change, coupled, fixture_hash, loop, sp
from check_return_equalizer import equalizer
from check_return_equalizer_overload import CYCLES, clipped_source
from check_return_swing_budget import channel_section
from screen_return_filter_parts import apply_parts, model_paths


def capture(deck,nodes,cycles,steps,count=10):
    stop=cycles/TONE
    dt=1/(steps*TONE)
    sp.load(deck)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save "+" ".join("v("+n+")" for n in nodes))
        sp.cmd(f"tran {dt:.12g} {stop:.12g} {(cycles-count-2)/TONE:.12g} {dt:.12g}")
        t=np.asarray(sp.vector("time"))
        if not len(t) or t[-1]<stop-1e-9:
            raise RuntimeError(f"Stopped before {stop} s: {sp.logs[-4:]}")
        phase=np.arange(512*count)/512
        grid=(cycles-count+phase)/TONE
        data={}
        for n in nodes:
            samples=np.interp(grid,t,np.asarray(sp.vector("v("+n+")")))
            mean_cycle=samples.reshape(count,512).mean(axis=0)
            fourier=2*np.fft.rfft(mean_cycle-mean_cycle.mean())/512
            data[n]=dict(fundamental_Vpk=float(abs(fourier[1])),harmonics_2_to_10_pct=float(100*np.linalg.norm(fourier[2:11])/abs(fourier[1])),
                         mean_cycle_V=mean_cycle.tolist(),range_V=[float(samples.min()),float(samples.max())])
        return data,float(t[-1])
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def run(job):
    files,xml,ch,monitor,setting,parts,mag=job
    print(f"{ch} J3 {'loaded' if monitor else 'empty'}: native normal + filter",flush=True)
    # Keep the native preamps, normal contact and input buffer. Discard the old 48k
    # test boundary: the two filter stages and their 60k input load are present.
    upstream=channel_section(coupled(files,xml,ch,monitor,None))
    r909,=(l for l in upstream.splitlines() if l.startswith("Rloop_909 "))
    upstream=change(upstream,r909,r909.rsplit(" ",1)[0]+f" {setting[2]:.14g}")
    upstream=change(upstream,"Rboundary low 0 48k",".temp 85\n"+equalizer(model_paths(files).model))
    upstream=apply_parts(upstream,parts)
    front,t_pre=capture(upstream,("external_send","jack_tip","low","signal"),96,256)

    # The averaged bridge draws no external input current beyond the capacitor
    # and resistor kept above. Its 21 dB voltage gain and output circuit stay here.
    print(f"{ch} J3 {'loaded' if monitor else 'empty'}: replay at bridge",flush=True)
    models=model_paths(files)
    downstream=hammond_bridge(models.sic,models.diode,"active",10e-6,1,mag)
    downstream=change(downstream,"Cinb divider signal 1.5u","* Isolated control node driven by saved filter voltage")
    downstream=change(downstream,"VINPUT pedal 0 DC 0 AC 1","VINPUT pedal 0 0")
    stim=clipped_source(front["signal"]["mean_cycle_V"],TONE).replace("VINPUT pedal 0 PWL(","Vreplay signal 0 PWL(")
    downstream=change(downstream,"Rinb signal 0 60000.0",stim)
    for leg,sign in (("p",1),("n",-1)):
        gain=sign*10**(setting[1]/20)/2
        downstream=change(downstream,f"Esrc{leg} src{leg} 0 signal 0 {5*sign}",
                          f"Bsrc{leg} src{leg} 0 V=7.5+({gain:.15g})*v(signal)")
    output,t_out=capture(downstream,("signal","fx_return","speaker"),CYCLES,384)
    imposed=np.asarray(front["signal"]["mean_cycle_V"])
    replay_error=float(max(abs(np.asarray(output["signal"]["mean_cycle_V"])-imposed)))
    assert replay_error < .0002
    return dict(channel=ch,J3_monitor=monitor,preamp_complete_s=t_pre,receiver_complete_s=t_out,
                upstream_deck_sha256=fixture_hash(upstream),downstream_deck_sha256=fixture_hash(downstream),
                input_replay_max_error_V=replay_error,
                input={n:{k:v for k,v in d.items() if k!="mean_cycle_V" or n=="signal"} for n,d in front.items()},
                receiver={n:{k:v for k,v in d.items() if k!="mean_cycle_V"} for n,d in output.items()})


def main(files):
    base=json.loads((SIM/"normalled-return-gain.json").read_text())
    setting=base["settings"]["bridge_21dB"]
    src=json.loads((SIM/"return-filter-parts.json").read_text())
    fitted,=(r for r in src["rows"] if r["grade"]=="measured" and r["cap_pF"]==[91,2.2])
    parts,=(r["values"] for r in fitted["corners"] if r["index"]==setting[0])
    winding=json.loads((SIM/"1608a-return-drive.json").read_text())
    selected,=(r for r in winding["rows"] if (r["state"],r["leakage_low_uH"],r["copper_scale"],r["magnetizing_basis"])==("active",10,1,"from_driven_winding"))
    with TemporaryDirectory() as tmp:
        xml=Path(tmp)/"main.xml"
        subprocess.run([loop.CLI,"sch","export","netlist","--format","kicadxml","-o",str(xml),str(BOARD)],check=True,capture_output=True)
        jobs=[(files,xml,ch,m,setting,parts,selected["assumed_low_magnetizing_H"]) for ch,m in
              (("dirty",True),("dirty",False),("clean",True))]
        with ProcessPoolExecutor(max_workers=3,max_tasks_per_child=1) as pool:
            rows=list(pool.map(run,jobs))
    for row in rows:
        matched=[r for r in base["runs"] if r["channel"]==row["channel"] and r["J3_monitor"]==row["J3_monitor"]
                 and r["return_design"]=="bridge_21dB" and r["volume_fraction"]==1]
        if matched:
            r,=matched
            row["paired_full_minus_replay_dB"]={n:float(20*np.log10(r["nodes"][n]["fundamental_Vpk"]/row[section][n]["fundamental_Vpk"]))
                                               for section,n in (("input","external_send"),("input","jack_tip"),("input","low"),
                                                                 ("receiver","fx_return"),("receiver","speaker"))}
    result=dict(checkpoint="CB-458",hardware_verified=False,source_mVpk=100,frequency_Hz=TONE,
                temperature_C=85,bridge_db=21,replayed_cycles=CYCLES,upstream_cycles=96,retained_upstream_cycles=10,
                matched_control_cases=["drive with J3 empty","clean with loaded J3"],rows=rows,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),BOARD,SIM/"return-filter-parts.json",
                              SIM/"return-bridge-gain-trim.json",SIM/"1608a-return-drive.json",*map(Path,files))},
                scope="Preserves the loaded filters and averaged bridge control, reruns the last ten input cycles as one mean cycle. Receiver starts at DC and is played for 32 cycles. This is a separate periodic-tone estimate, not the full 96 ms startup or a physical measurement.")
    path=SIM/"normalled-bridge-replay.json"
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    tmp.replace(path)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=3)
    main(parser.parse_args().models)
