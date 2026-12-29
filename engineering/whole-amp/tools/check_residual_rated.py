"""CB-440. Test rated playback with two independently wired residual-voltage monitors."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_bias_reserve_proof import divider_loads
from check_grid_bias_hold import MAINS, SIM, build_bases
from check_hold_branch_rated import rated
from check_hot_rated_protection import baseline

NODES = ("b_main","mid","b_screen","screen_limited")
R_HIGH = 12e6
R_LOW = 20e3
R_TOL = .001 + .000025*75


def monitor_load():
    # Both resistor arms terminate at the buffered +1.65 V reference. At DC
    # their series resistance is the rail load. Use the minimum hot resistance.
    resistance = (R_HIGH+R_LOW)*(1-R_TOL)
    paths = [f"R440{branch}{n} {n} proof_ref {resistance:.3f}" for branch in "ab" for n in NODES]
    # Paired startup blocking diodes point towards the disabled converter.
    # Its source pin is open and the divider (including its fifth sense tap)
    # stays in place. Follow the lowest hot ground-leg resistance at rest.
    paths.extend(("D440a bias_grid d440 DI_BAV199","D440b d440 p440 DI_BAV199",
                  "R440ground p440 0 38610","R440start p440 proof_ref 10.12meg",
                  "Rproofopen hold_cap proof_r 1e12","Rproofload proof_r proof_shunt 20k","Rproofshunt proof_shunt 0 2k"))
    return divider_loads()+"\n".join(paths)+"\n"


def main(models,cache):
    parent=SIM/"bias-reserve-rated.json"
    previous=SIM/"preamp-winding-restart.json"
    calibration=SIM/"winding-calibration.json"
    params={round(r["mains_V"]):r["params"] for r in json.loads(previous.read_bytes())["rows"] if r["params"]["preload_ohm"]==96900}
    parent_rows=json.loads(parent.read_bytes())["rows"]
    drives={r["mains_V"]:r["assessment"]["input_mVpk"] for r in parent_rows}
    deps=[parent,previous,calibration,Path(__file__),SIM/"independent-bias-isolation.json",*(Path(__file__).with_name(f) for f in ("check_hold_branch_rated.py","check_bias_reserve_proof.py","check_hold_component_faults.py")),*(Path(m) for m in models)]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in deps}
    fingerprint=sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/"audio.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        native=build_bases(models,xml)
        bases={v:deck.replace(".end\n",monitor_load()+".end\n") for v,deck in native.items()}
        dest=cache or Path(tmp)/"cases"
        dest.mkdir(parents=True,exist_ok=True)
        with ProcessPoolExecutor(max_workers=6) as pool:
            rows=list(pool.map(partial(rated,bases=bases,drives=drives,params=params,calibration=json.loads(calibration.read_bytes()),cache=dest,fingerprint=fingerprint),MAINS))
    record=dict(checkpoint="CB-440",hardware_verified=False,nodes=NODES,load_ohms_per_branch=(R_HIGH+R_LOW)*(1-R_TOL),
                source_sha256=hashes,rows=rows,scope="Matched 25 W clean-channel drive into 8 ohms. Two residual divider branches per node at minimum resistance, prior four loaded bias channels, disabled paired startup branch and its fifth sense load. No monitor electronic supply current is drawn from these HV nodes. DC reference behavior is ideal.")
    (SIM/"residual-monitor-rated.json").write_text(json.dumps(record,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("models",nargs=4)
    args.add_argument("--cache",type=Path)
    options=args.parse_args()
    main(options.models,options.cache)
