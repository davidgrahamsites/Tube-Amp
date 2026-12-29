"""CB-437. Screen an isolated EL34 grid-bias reservoir in the warm six-tube circuit."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_hot_rated_protection import SIM, baseline, candidate, driven_deck, replay_winding
from check_output_bias_loss import FAULT, IncompleteTransient, fault_deck
from check_output_copper_drive import SP
from check_output_shutdown import DELAY, rolling

RESULT = SIM / "grid-bias-hold.json"
MAINS = (108, 120, 132, 198, 220, 242)
FAULTS = ("C28 short", "D7 short", "R40 open")
SENSE = ("bias_out", "bias_grid", "bias_raw", "bias_filter", "b_main", "mid",
         "b_screen", "b_pre", "b_early", "href", "screen_limited", "speaker",
         "ot_pa", "ot_pb", "pa_w", "pb_w", "el34_sa", "el34_sb",
         "k_a", "k_b", "el34_ga", "el34_gb")
TRACK = "Btracking bias_grid BIAS_OUT V=min(10,0*V(B_SCREEN,screen_limited))"
FAULT_GRID = 20e-6
SMALL = (1.76, 2.09e6, 20.)
HELD = (8., 2.09e6, 20.)
NOMINAL = (10., 2.2e6, 0.)


def digest(s):
    return sha256(s.encode()).hexdigest()


def traces(deck, end, step, nodes):
    SP.load(deck)
    SP.cmd("option itl4=300")
    SP.cmd("save " + " ".join(f"v({n})" for n in nodes) + " i(vline)")
    SP.cmd(f"tran {step} {end} 0 {step}")
    t = np.asarray(SP.vector("time"))
    if len(t) < 2 or t[-1] < end - 1e-8:
        reason = f"stopped at {t[-1] if len(t) else 0.:.8f} s: {SP.logs[-3:]}"
        SP.cmd("destroy all")
        raise IncompleteTransient(reason)
    waves = {n: np.asarray(SP.vector(f"v({n})")).copy() for n in nodes}
    waves["primary_A"] = np.asarray(SP.vector("i(vline)")).copy()
    t = t.copy()
    SP.cmd("destroy all")
    return t, waves


def network(deck, trial):
    if trial is None:
        return deck
    cap, bleed, leak = trial
    assert deck.count(TRACK) == 1
    parts = [f"Dhold bias_grid bias_out hvrect", f"Rhold bias_grid 0 {bleed:g}",
             f"Bhold_leak 0 bias_grid I={leak:g}u*min(1,max(0,-V(bias_grid)))"]
    if cap:
        parts.append(f"Chold bias_grid 0 {cap:g}u")
    return deck.replace(TRACK, "\n".join(parts))


def replace_initials(deck, seeds):
    old = re.search(r"(?m)^\.ic .+$", deck)
    assert old
    nodes = re.findall(r"v\(([^)]+)\)=", old[0])
    nodes += [n for n in ("bias_raw", "bias_grid") if n not in nodes]
    return deck[:old.start()] + ".ic " + " ".join(f"v({n})={seeds[n]:.12g}" for n in nodes) + deck[old.end():]


def precondition(deck, trial):
    # With the reservoir omitted the grid bus follows the conducting diode.
    # Seed from a settled quiet mains phase to avoid preserving an arbitrary
    # CB-354 initial voltage on the new, slowly discharging capacitor.
    bare = (0., trial[1], trial[2]) if trial else None
    t, w = traces(network(deck, bare), 1.2, 35e-6, SENSE[:10])
    seeds = {k: float(v[-1]) for k, v in w.items()}
    seeds["bias_grid"] = float(w["bias_grid"][t > 1.1].min())
    return seeds


def simulate(base, trial, seeds, fault, end, step, command=None, drive=0.):
    deck = network(driven_deck(base, drive), trial)
    deck = replace_initials(deck, seeds)
    deck = fault_deck(deck, fault, command)
    t, waves = traces(deck, end, step, SENSE)
    grid = np.arange(round(end / FAULT_GRID) + 1) * FAULT_GRID
    w = {n: np.interp(grid, t, v) for n, v in waves.items()}
    prior = (grid >= FAULT-.1) & (grid < FAULT)
    prev = (grid >= FAULT-.2) & (grid < FAULT-.1)
    after = grid >= FAULT
    crossed = np.flatnonzero(after & (w["bias_out"] >= -30))
    rp = float(re.search(r"(?m)^RPA OT_PA PA_W (\S+)", deck)[1])
    rg2 = float(re.search(r"(?m)^R41 screen_limited EL34_SA (\S+)", deck)[1])
    n = round(.1 / FAULT_GRID)
    tm = grid[n-1:]
    plot_t = np.arange(FAULT, end + 1e-8, .01)
    plot = {k: np.interp(plot_t, grid, w[k]).tolist() for k in ("bias_out","bias_grid","b_main")}
    thermal = {}
    for side in "ab":
        plate = w["ot_p"+side]
        screen = w["el34_s"+side]
        cathode = w["k_"+side]
        for mode, power in (("plate", (w["p"+side+"_w"]-plate)/rp*(plate-cathode)),
                            ("screen", (w["screen_limited"]-screen)/rg2*(screen-cathode))):
            avg = rolling(power,n)
            key = mode+"_"+side
            thermal[key] = {"max_100ms_W":float(avg[tm>=FAULT].max()), "last_100ms_W":float(avg[-1])}
            plot[key] = np.interp(plot_t,tm,avg).tolist()
    result = dict(mains_V=None, trial=trial, fault=fault, drive_mVpk=drive,
                  deck_sha256=digest(deck), end_s=end, step_us=step*1e6, points=len(t),
                  upstream_command_s=float(grid[crossed[0]]) if len(crossed) else None,
                  forced_command_s=command, prefault_upstream_V=float(w["bias_out"][prior].mean()),
                  prefault_grid_V=float(w["bias_grid"][prior].mean()),
                  prefault_grid_drift_V=float(w["bias_grid"][prior].mean()-w["bias_grid"][prev].mean()),
                  final_grid_V=float(w["bias_grid"][-1]), final_rail_V=float(w["b_main"][-1]),
                  final_primary_A_rms=float(np.sqrt(np.mean(w["primary_A"][-n:]**2))),
                  thermal=thermal, time_s=plot_t.tolist(), trace=plot)
    if command is not None:
        i = np.searchsorted(grid, command+DELAY)
        result.update(grid_at_open_V=float(w["bias_grid"][i]),rail_at_open_V=float(w["b_main"][i]),
                      final_grid_to_cathode_V=[float((w["el34_g"+s]-w["k_"+s])[-n:].mean()) for s in "ab"])
        assert result["final_primary_A_rms"] < 1e-5
    if drive:
        audio_t = end + (np.arange(25600)/256-100)*.001
        speaker = np.interp(audio_t,t,waves["speaker"])
        harmonics = 2*abs(np.fft.rfft(speaker)[np.arange(1,11)*100])/len(audio_t)
        result.update(power_W=float(harmonics[0]**2/16),
                      thd_pct=float(100*np.linalg.norm(harmonics[1:])/harmonics[0]))
    return result


def run_job(job, bases, seeds, cache, fingerprint):
    v, trial, fault, end, step, command, drive = job
    key = digest(fingerprint + repr(job))
    file = Path(cache) / (key + ".json")
    if file.exists():
        return json.loads(file.read_bytes())
    failures = []
    for maximum in (step, step/2, step/4):
        try:
            r = simulate(bases[v],trial,seeds[v,trial],fault,end,maximum,command,drive)
        except IncompleteTransient as e:
            failures.append(str(e))
            continue
        r.update(mains_V=v, requested_step_us=step*1e6, incomplete_attempts=failures)
        with TemporaryDirectory(dir=cache) as temp:
            f = Path(temp)/"case.json"
            f.write_text(json.dumps(r,allow_nan=False))
            f.replace(file)
        return r
    raise IncompleteTransient((job, failures))


def seed_job(item, bases):
    v, trial = item
    return item, precondition(bases[v],trial)


def build_bases(models, xml):
    mag = json.loads((SIM/"hot-rated-protection.json").read_bytes())["winding"]
    old = json.loads((SIM/"output-bias-loss.json").read_bytes())
    expected = {r["mains_V"]:r["base_sha256"] for r in old["open"] if r["fault"]=="healthy"}
    runs = json.loads((SIM/"preamp-winding-restart.json").read_bytes())["rows"]
    bases = {}
    for row in runs:
        if row["params"]["preload_ohm"] != 96900:
            continue
        v = round(row["mains_V"])
        def apply(deck, end, factor, rp, r4, r8):
            return {"deck":driven_deck(candidate(deck,mag),0)}
        base = replay_winding(row,"hot_copper",models,xml,apply)["trace"]["deck"]
        assert digest(base) == expected[v]
        bases[v] = base
    return bases


def main(args):
    inputs = [SIM/f for f in ("output-bias-loss.json","preamp-winding-restart.json",
              "hot-rated-protection.json","hot-rated-protection-nominal-high.json")]
    hashes = {p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),*inputs,*(Path(m) for m in args.models))}
    fingerprint = digest(json.dumps(hashes,sort_keys=True))
    with TemporaryDirectory() as temp, ProcessPoolExecutor(max_workers=args.workers) as pool:
        cache = args.cache or Path(temp)/"cases"
        Path(cache).mkdir(parents=True,exist_ok=True)
        xml = str(Path(temp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml",
                        "-o",xml,str(baseline.amp.BOARD)],check=True)
        bases = build_bases(args.models,xml)
        drives = {round(r["mains_V"]):r["attempts"][-1]["input_mVpk"] for p in inputs[2:]
                  for r in json.loads(p.read_bytes())["rows"]}
        configurations = [(v,HELD) for v in MAINS] + [(v,SMALL) for v in (132,242)]
        seed_pairs = configurations + [(v,None) for v in MAINS] + [(v,NOMINAL) for v in MAINS]
        seeds = dict(pool.map(partial(seed_job,bases=bases),seed_pairs))
        solve = partial(run_job,bases=bases,seeds=seeds,cache=cache,fingerprint=fingerprint)
        def batch(label,jobs):
            result = []
            for r in pool.map(solve,jobs):
                result.append(r)
                print(label,r["mains_V"],r["trial"],r["fault"],round(r["thermal"]["plate_a"]["max_100ms_W"],2),flush=True)
            return result
        healthy = batch("quiet",[(v,k,"healthy",1.4,30e-6,None,0.) for v,k in seed_pairs])
        crossing = batch("crossing",[(v,k,f,1.55,25e-6,None,0.) for v,k in configurations for f in FAULTS])
        closed_jobs = []
        for r in crossing:
            cmd = r["upstream_command_s"]
            assert cmd is not None
            closed_jobs.append((r["mains_V"],tuple(r["trial"]),r["fault"],cmd+DELAY+3.0,25e-6,cmd,0.))
        closures = batch("shutdown",closed_jobs)
        audio_jobs = [(v,k,"healthy",1.4,1/256000,None,drives[v]) for v in MAINS for k in (None,HELD,NOMINAL)]
        audio = batch("rated",audio_jobs)
        worst = max((r for r in closures if tuple(r["trial"])==HELD),
                    key=lambda r:max(r["thermal"]["plate_"+s]["max_100ms_W"] for s in "ab"))
        k = tuple(worst["trial"]); v = worst["mains_V"]; f = worst["fault"]
        q = batch("fine-crossing",[(v,k,f,1.55,12.5e-6,None,0.)])[0]
        c = q["upstream_command_s"]
        fine = batch("fine-shutdown",[(v,k,f,c+DELAY+3.,12.5e-6,c,0.)])[0]
    result=dict(checkpoint="CB-437",scope="Warm quiet grid-bias hold-up. A generic rectifier charges a common capacitor from the existing bias trim. Trial leakage is a sensitivity, not a guaranteed component limit. An ideal upstream −30 V detector commands a primary opening 20 ms later. Real actuator, cold-start sequencing, long shutdown tails and individual grid wires are outside the model.",hardware_verified=False,source_sha256=hashes,base_sha256={v:digest(s) for v,s in bases.items()},trial_units=["microfarads","ohms","microamps"],healthy=healthy,crossing=crossing,closed=closures,rated=audio,fine=[q,fine])
    RESULT.write_text(json.dumps(result,allow_nan=False,indent=1)+"\n")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=4,help="SiC, US1G, BAV199, US1M vendor models")
    parser.add_argument("--workers",type=int,default=4,choices=range(1,9))
    parser.add_argument("--cache",type=Path)
    main(parser.parse_args())
