"""Recheck the 25 W operating point with permanent reserve-readout dividers fitted."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_bias_reserve_proof import divider_loads
from check_grid_bias_hold import SIM, MAINS, build_bases
from check_hold_branch_rated import rated
from check_hot_rated_protection import baseline

RESULT=SIM/"bias-reserve-rated.json"


def main(models, cache):
    parent=SIM/"grid-bias-hold-rated.json"
    original=json.loads(parent.read_bytes())["rows"]
    drives={r["mains_V"]:r["assessment"]["input_mVpk"] for r in original}
    previous=SIM/"preamp-winding-restart.json"
    params={round(r["mains_V"]):r["params"] for r in json.loads(previous.read_bytes())["rows"] if r["params"]["preload_ohm"]==96900}
    calibration=SIM/"winding-calibration.json"
    deps=[parent,previous,calibration,Path(__file__),*(Path(__file__).with_name(n) for n in (
        "check_hold_branch_rated.py","check_bias_reserve_proof.py","bias_reserve_measurement.py")),
        *(Path(m) for m in models)]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in deps}
    stamp=sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    with TemporaryDirectory() as tmp:
        path=cache or Path(tmp)/"rated"
        Path(path).mkdir(parents=True,exist_ok=True)
        xml=str(Path(tmp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        native=build_bases(models,xml)
        # During playing the test switch is open. Its load and shunt remain
        # connected to the current-sense divider; the three voltage dividers stay live.
        load=divider_loads()+"Rproofopen hold_cap proof_r 1e12\nRproofload proof_r proof_shunt 20k\nRproofshunt proof_shunt 0 2k\n"
        bases={v:b.replace(".end\n",load+".end\n") for v,b in native.items()}
        with ProcessPoolExecutor(max_workers=6) as pool:
            rows=list(pool.map(partial(rated,bases=bases,drives=drives,params=params,calibration=json.loads(calibration.read_bytes()),cache=path,fingerprint=stamp),MAINS))
    RESULT.write_text(json.dumps(dict(checkpoint="CB-438",hardware_verified=False,source_sha256=hashes,
        scope="CB-437 BAV199, 8 µF with 100 kΩ branch and 20 µA grid leakage, now with three permanent 10.12 MΩ divider loads and the metering shunt. 4.8 s matched-power and winding test. Readout electronics are represented by their DC loading.",rows=rows),indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("models",nargs=4);parser.add_argument("--cache",type=Path)
    args=parser.parse_args();main(args.models,args.cache)
