"""CB-437. Place a resistor in the hold-capacitor branch and check each bias fault."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_grid_bias_hold import HELD, SENSE, SIM, DELAY, build_bases, simulate, traces
from check_hold_component_faults import disturb, observe, physical
from check_hot_rated_protection import baseline
from check_output_bias_loss import IncompleteTransient

RESULT = SIM / "grid-bias-hold-branch.json"


def screened(job, bases, seeds):
    v, resistance, fault = job
    deck = physical(bases[v],HELD[0])
    cap = "Chold bias_grid 0 8u"
    assert deck.count(cap)==1
    deck = deck.replace(cap, f"Rholdbranch bias_grid hold_cap {resistance}\nChold hold_cap 0 8u")
    deck = disturb(deck,fault)
    if fault=="hold capacitor short":
        switch = "Sholdfault bias_grid 0 "
        assert deck.count(switch)==1
        deck = deck.replace(switch,"Sholdfault hold_cap 0 ")
    # The initial capacitor voltage equals the seeded, charged grid supply.
    deck=deck.replace(".end\n",f".ic v(hold_cap)={seeds[v]['bias_grid']:.12g}\n.end\n")
    seen = observe(deck,seeds[v],fault) if v>=150 else None
    assert seen is not None, "This follow-up uses the 50 Hz detector fixture."
    events = [x for x in seen["commands"].values() if x is not None]
    cmd = min(events) if events else None
    stop = cmd+DELAY+3.0 if cmd is not None else 4.4
    failures=[]
    for step in (25e-6,12.5e-6,6.25e-6):
        try:
            result=simulate(deck,None,seeds[v],fault,stop,step,cmd)
        except IncompleteTransient as e:
            failures.append(str(e))
            continue
        result.update(mains_V=v,trial=HELD,series_ohm=resistance,observed=seen,incomplete_attempts=failures)
        return result
    raise IncompleteTransient((job,failures))


def main(models):
    with TemporaryDirectory() as temp:
        xml=str(Path(temp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        bases=build_bases(models,xml)
        seeds={}
        for v in (198,242):
            t,w=traces(physical(bases[v],0.),1.2,35e-6,SENSE[:10])
            seeds[v]={k:float(x[-1]) for k,x in w.items()}
            seeds[v]["bias_grid"]=float(w["bias_grid"][t>1.1].min())
        # Exercise the lower and higher 220 V service settings.
        jobs=[(v,100000,fault) for v in (198,242) for fault in
              ("C28 short","D7 short","R40 open","hold diode open","hold capacitor short")]
        with ProcessPoolExecutor(max_workers=5) as pool:
            rows=[]
            for r in pool.map(partial(screened,bases=bases,seeds=seeds),jobs):
                rows.append(r)
                print(r["mains_V"],r["fault"],r["observed"]["commands"],
                      max(r["thermal"]["plate_"+s]["max_100ms_W"] for s in "ab"),flush=True)
    deps=[Path(__file__),Path(__file__).with_name("check_hold_component_faults.py"),
          Path(__file__).with_name("check_grid_bias_hold.py"),Path(models[2]),SIM/"output-bias-loss.json"]
    result=dict(checkpoint="CB-437",hardware_verified=False,series_ohm=100000,trial=HELD,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in deps},rows=rows)
    RESULT.write_text(json.dumps(result,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("models",nargs=4)
    main(parser.parse_args().models)
