"""CB-437. Check a BAV199 charging diode and two single faults in the trial reservoir."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_grid_bias_hold import HELD, SENSE, SIM, FAULT, FAULT_GRID, DELAY, build_bases, network, replace_initials, simulate, traces
from check_hot_rated_protection import baseline
from check_output_bias_loss import detect, fault_deck, IncompleteTransient

RESULT = SIM / "grid-bias-hold-component-faults.json"


def physical(deck, cap):
    applied = network(deck,(cap,HELD[1],HELD[2]))
    part = "Dhold bias_grid bias_out hvrect"
    assert applied.count(part) == 1 and ".MODEL DI_BAV199 " in applied
    return applied.replace(part,"Dhold bias_grid bias_out DI_BAV199")


def disturb(base, fault):
    if fault not in ("hold diode open","hold capacitor short"):
        return base
    if fault == "hold diode open":
        base = base.replace("Dhold bias_grid bias_out","Dhold bias_grid hold_k")
        nodes = "hold_k bias_out"
        start, stop = 1, 0
    else:
        nodes = "bias_grid 0"
        start, stop = 0, 1
    extra = (f"Vholdfault h_event 0 PWL(0 {start} {FAULT} {start} {FAULT+1e-6} {stop})\n"
             f"Sholdfault {nodes} h_event 0 h_switch\n.model h_switch SW(Ron=.1 Roff=1e12 Vt=.5 Vh=.01)\n")
    return base.replace(".end\n",extra+".end\n")


def observe(base, seeds, fault):
    deck = fault_deck(replace_initials(base,seeds),fault,None)
    end = 4.4
    nodes = ("bias_out","bias_grid","htct","heater","sense_a","sense_b")
    t, waves = traces(deck,end,20e-6,nodes)
    grid = np.arange(round(end/FAULT_GRID)+1)*FAULT_GRID
    w = {n:np.interp(grid,t,x) for n,x in waves.items()}
    commands = {}
    for name, node in (("upstream","bias_out"),("held","bias_grid")):
        crossed = np.flatnonzero((grid>=FAULT)&(w[node]>=-30))
        commands[name] = float(grid[crossed[0]]) if len(crossed) else None
    commands["current"] = detect(grid,w,50)["latest_command_s"]
    return dict(commands=commands, reverse_peak_V=float(max(w["bias_out"]-w["bias_grid"])),
                capacitor_peak_V=float(max(abs(w["bias_grid"]))), minimum_upstream_V=float(w["bias_out"].min()),
                final_held_V=float(w["bias_grid"][-1]), end_s=end,deck_sha256=sha256(deck.encode()).hexdigest())


def study(fault, deck, seeds):
    base = disturb(physical(deck,HELD[0]),fault)
    observed = observe(base,seeds,fault)
    commands = observed["commands"]
    results = {}
    # The current channels stay in service with either proposed bias detector.
    for scheme, watched in (("upstream plus current",("upstream","current")),
                            ("both bias nodes plus current",("upstream","held","current"))):
        events = [commands[k] for k in watched if commands[k] is not None]
        if not events:
            results[scheme] = None
            continue
        command = min(events)
        prior = next((s for s in results.values() if s and s["forced_command_s"]==command),None)
        if prior:
            results[scheme] = prior
            continue
        for step in (25e-6,12.5e-6,6.25e-6):
            try:
                row = simulate(base,None,seeds,fault,command+DELAY+3.0,step,command)
            except IncompleteTransient:
                continue
            row.update(mains_V=242,trial=HELD)
            results[scheme] = row
            break
        if scheme not in results:
            raise IncompleteTransient((fault,scheme))
    return dict(fault=fault,observed=observed,actions=results)


def main(models):
    with TemporaryDirectory() as temp:
        xml = str(Path(temp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        base = build_bases(models,xml)[242]
        t,w = traces(physical(base,0.),1.2,35e-6,SENSE[:10])
        seeds = {k:float(x[-1]) for k,x in w.items()}
        seeds["bias_grid"] = float(w["bias_grid"][t>1.1].min())
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows = list(pool.map(partial(study,deck=base,seeds=seeds),("C28 short","hold diode open","hold capacitor short")))
    sources = [Path(__file__),Path(__file__).with_name("check_grid_bias_hold.py"),Path(models[2]),SIM/"output-bias-loss.json"]
    result=dict(checkpoint="CB-437",hardware_verified=False,mains_V=242,trial=HELD,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
                base_sha256=sha256(base.encode()).hexdigest(),rows=rows)
    RESULT.write_text(json.dumps(result,allow_nan=False,indent=1)+"\n")
    for r in rows:
        print(r["fault"],r["observed"]["commands"],flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=4)
    main(parser.parse_args().models)
