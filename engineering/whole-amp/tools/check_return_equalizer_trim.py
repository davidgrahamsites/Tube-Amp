"""Test a single capacitor substitution from the pedal jack through the nonlinear receiver."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from check_return_bridge_waveform import LEG_R, SIM, change, measure, sp
from check_return_equalizer import MODEL_SHA, circuit, native_and_port


def assemble(args, cap):
    cases = json.loads((SIM/"1608a-return-drive.json").read_text())["rows"]
    anchor, = (r for r in cases if (r["state"],r["leakage_low_uH"],r["copper_scale"],r["magnetizing_basis"])
               == ("active",10,1,"from_driven_winding"))
    deck = circuit(args,anchor)
    return change(deck,"Ceq1_c20 eq1_out eq1_m 82p",f"Ceq1_c20 eq1_out eq1_m {cap}p")


def run(job):
    args, cap, frequency, step_fraction = job
    deck = assemble(args, cap)
    source = f"Bpedal pedal 0 V=1.35*min(time*{frequency}/2,1)*sin(2*pi*{frequency}*time)"
    deck = change(deck, "VINPUT pedal 0 DC 0 AC 1", source)
    for leg, sign in (("p", 5), ("n", -5)):
        deck = change(deck, f"Esrc{leg} src{leg} 0 signal 0 {sign}",
                      f"Bsrc{leg} src{leg} 0 V=7.5+({sign})*v(signal)")
    cycles = 18
    step = 1 / (frequency * step_fraction)
    nodes = ("tip","signal","srcp","legp","srcn","legn","fx_return")
    sp.load(deck)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save " + " ".join(f"v({n})" for n in nodes))
        stop = cycles / frequency
        sp.cmd(f"tran {step:.12g} {stop:.12g} 0 {step:.12g}")
        t = np.asarray(sp.vector("time"))
        assert t[-1] >= stop-1e-12, (frequency,cap,t[-1],sp.logs[-5:])
        series = {n: np.array(sp.vector(f"v({n})")) for n in nodes}
        assert all(np.isfinite(v).all() for v in series.values())
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    phase = np.arange(8192)/8192
    grid = (cycles-1 + phase) / frequency
    waves = {n:np.interp(grid,t,y) for n,y in series.items()}
    def amplitude(wave):
        return abs(2*np.mean(wave*np.exp(-2j*np.pi*phase)))
    watts = sum(waves["src"+leg]*(waves["src"+leg]-waves["leg"+leg])/LEG_R for leg in ("p","n"))
    prior = np.interp(grid-1/frequency,t,series["fx_return"])
    return dict(stage1_feedback_cap_pF=cap, Hz=frequency, max_step_ns=step*1e9,
                deck_sha256=sha256(deck.encode()).hexdigest(), completed_s=float(t[-1]),
                tip_fundamental_Vpk=amplitude(waves["tip"]),
                averaged_bridge_drive_Vpk=amplitude(waves["srcp"]-waves["srcn"]),
                receiver_fundamental_Vpk=amplitude(waves["fx_return"]), receiver_peak_V=max(abs(waves["fx_return"])),
                last_cycle_change_V=max(abs(waves["fx_return"]-prior)), average_bridge_real_output_W=np.mean(watts))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("sic","diode","model"):
        cli.add_argument(key, type=Path)
    cli.add_argument("--workers",type=int,default=3)
    cli.add_argument("--cache",type=Path)
    args = cli.parse_args()
    assert sha256(args.model.read_bytes()).hexdigest() == MODEL_SHA
    models = SimpleNamespace(sic=str(args.sic),diode=str(args.diode),model=str(args.model))
    window = json.loads((SIM/"transformer-return-window.json").read_text())
    ref, _, _ = native_and_port(models, "active", window)
    small = {}
    for cap in (82,91):
        dat = measure(assemble(models,cap),["v(fx_return)","v(tip)"])
        band = [20*np.log10(abs(dat[f]["v(fx_return)"]/dat[f]["v(tip)"]/ref[f])) for f in ref if f<=20000]
        small[cap] = [min(band), max(band)]
    jobs = [(models,cap,hz,substeps) for cap in (82,91) for hz in (20000,1000,20)
            for substeps in ((1200,2400) if hz==20000 else (512,))]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        waiting = {}
        for job in jobs:
            _,cap,hz,substeps = job
            key = sha256((assemble(models,cap)+str((hz,substeps))+
                          sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
            path = args.cache/f"{key}.json" if args.cache else None
            if path and path.exists():
                rows.append(json.loads(path.read_text()))
            else:
                waiting[pool.submit(run,job)] = path
        for task in as_completed(waiting):
            row = task.result()
            path = waiting[task]
            if path:
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(json.dumps(row,indent=2,allow_nan=False)+"\n")
            rows.append(row)
            print(row,flush=True)
    bounds = {r["Hz"]:r["receiver_Vpk"] for r in window["strong_sines"] if r["state"]=="active"}
    for row in rows:
        lo,hi = bounds[row["Hz"]]
        row["target_range_Vpk"] = [lo,hi]
        row["in_range"] = bool(lo <= row["receiver_fundamental_Vpk"] <= hi)
    result = dict(checkpoint="CB-400", hardware_verified=False, audio_band_difference_dB=small,
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (
                      args.sic,args.diode,args.model,SIM/"1608a-return-drive.json",
                      SIM/"transformer-return-window.json",SIM/"return-fixed-equalizer.json",Path(__file__))},
                  rows=sorted(rows,key=lambda r:(r["stage1_feedback_cap_pF"],r["Hz"],r["max_step_ns"])))
    (SIM/"return-equalizer-trim.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
