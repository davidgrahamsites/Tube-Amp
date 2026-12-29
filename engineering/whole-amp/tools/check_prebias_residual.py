"""CB-439. Trace stored plate/screen voltage when the startup-bias branch is active."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import numpy as np

from check_bias_reserve_proof import divider_loads, fixture
from check_grid_bias_hold import SIM, SENSE, build_bases, traces, FAULT, DELAY
from check_hold_component_faults import physical
from check_hot_rated_protection import baseline
from check_output_bias_loss import fault_deck, IncompleteTransient
from check_prebias_transfer import SPAN

OPEN = FAULT+DELAY
END = OPEN+3.


def warm(job):
    v,base=job
    bare=physical(base,0.).replace(".end\n",divider_loads().replace("hold_cap","bias_grid")+".end\n")
    t,w=traces(bare,1.2,35e-6,SENSE[:10])
    seeds={n:float(a[-1]) for n,a in w.items()}
    seeds["bias_grid"]=float(w["bias_grid"][t>1.1].min())
    deck=fixture(base,seeds,10,"load open")
    # Converter can establish negative bias while T1 opens. The test load is
    # held open through the entire charged-rail test. Model the 20 ms rise as
    # a trial waveform; it is not a JCE03 turn-on timing specification.
    branch=f"""Vpreaux pin11 0 PWL(0 0 {FAULT} 0 {OPEN} {-48-SPAN})
Rprehi pin11 pre 6732
Rprelo pre 0 39390
Rsensepre pre proof_ref 10.12meg
Dpre bias_grid pre DI_BAV199
"""
    deck=fault_deck(deck.replace(".end\n",branch+".end\n"),"healthy",FAULT)
    nodes=("b_main","b_screen","screen_limited","ot_pa","ot_pb","el34_sa","el34_sb","k_a","k_b","bias_grid","hold_cap")
    for step in (35e-6,17.5e-6,8.75e-6):
        try:
            t,w=traces(deck,END,step,nodes)
            break
        except IncompleteTransient:
            if step==8.75e-6:raise
    released=t>OPEN+.025
    assert np.max(np.abs(w["primary_A"][released]))<1e-5
    # Report socket electrode voltages with respect to each cathode. Include
    # the main and raw screen banks in the residual-voltage interlock.
    plate=np.maximum(w["ot_pa"]-w["k_a"],w["ot_pb"]-w["k_b"])
    screen=np.maximum(w["el34_sa"]-w["k_a"],w["el34_sb"]-w["k_b"])
    idx=np.linspace(OPEN,END,301)
    trace={name:np.interp(idx,t,val).tolist() for name,val in
           (("plate_V",plate),("screen_V",screen),("main_V",w["b_main"]),("raw_screen_V",w["b_screen"]),("grid_V",w["bias_grid"]))}
    return dict(mains_V=v,contact_open_s=OPEN,step_us=step*1e6,time_after_open_s=(idx-OPEN).tolist(),
                trace=trace,peak_primary_after_25ms_A=float(np.max(np.abs(w["primary_A"][released]))),
                low_rails_seen=bool(np.any(np.maximum(w["b_main"],w["b_screen"])[released]<=4)),
                deck_sha256=sha256(deck.encode()).hexdigest())


def passive(initial, factor, branch):
    # A reduced discharge trial retains the bank bleeders and two raw-screen
    # resistor paths. The choke has negligible DC drop relative to the bleed
    # paths, so use a common downstream reservoir voltage. A floating bank
    # midpoint is a separate state even when a balancing resistor is open.
    ctop,cbot,cscreen=np.array((220.,220.,50.))*factor*1e-6
    cap=np.array([[ctop+cscreen,-ctop],[-ctop,ctop+cbot]])
    gt=0. if branch=="upper open" else 1/(220e3*1.05)
    gb=0. if branch=="lower open" else 1/(220e3*1.05)
    gs=1/(246e3*1.05)+1/(330e3*1.05)
    g=np.array([[gt+gs,-gt],[-gt,gt+gb]])
    system=-np.linalg.solve(cap,g)
    rates,vectors=np.linalg.eig(system)
    weights=np.linalg.solve(vectors,np.array([initial,initial/2]))
    def state(t):
        return vectors@(np.exp(rates*t)*weights)
    low,high=0.,2000.
    assert state(low)[0]>4>state(high)[0]
    for _ in range(55):
        mid=(low+high)/2
        if state(mid)[0]>4:
            low=mid
        else:
            high=mid
    cross=high
    vbank,vmid=state(cross)
    joules=(ctop*(vbank-vmid)**2+cbot*vmid**2+cscreen*vbank**2)/2
    return dict(start_bank_V=initial,capacitor_factor=factor,bleeders=branch,bank_4V_s=cross,
                midpoint_at_4V_V=float(vmid),capacitor_energy_at_4V_J=float(joules))


def main(models):
    with TemporaryDirectory() as temp:
        xml=str(Path(temp)/"audio.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        bases=build_bases(models,xml)
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(warm,[(v,bases[v]) for v in (198,242)]))
    trials=[passive(start,fac,br) for start in (380.,480.) for fac in (.8,1.2)
            for br in ("both present","upper open","lower open")]
    result=dict(checkpoint="CB-439",hardware_verified=False,warm=rows,passive=trials,
                upper_voltage_trial_V=5.,input_error_trial_V=1.,indicated_limit_V=4.,
                scope="Two coupled warm, quiet starts of shutdown with retained negative grid bias. Separately, a passive two-state RC example omits tube conduction, disconnected preamp, other screen loads, dielectric absorption and capacitor leakage. The latter timing is illustrative, not a guaranteed wait or a service discharge criterion.",
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in [
                    Path(__file__),Path(__file__).with_name("check_prebias_transfer.py"),Path(__file__).with_name("check_bias_reserve_proof.py"),SIM/"grid-bias-hold-branch.json",*(Path(m) for m in models)]})
    (SIM/"independent-bias-residual.json").write_text(json.dumps(result,indent=1,allow_nan=False)+"\n")
    for r in rows:print(r["mains_V"],{k:round(a[-1],2) for k,a in r["trace"].items()},r["low_rails_seen"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("models",nargs=4)
    main(p.parse_args().models)
