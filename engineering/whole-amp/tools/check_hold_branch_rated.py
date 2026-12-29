"""Re-match the candidate 100 kΩ bias-reservoir branch to the 25 W playback test."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_grid_bias_hold import SIM, SENSE, HELD, MAINS, SP, build_bases, traces, replace_initials
from check_hold_component_faults import physical
from check_hot_rated_protection import baseline, driven_deck
from check_winding_sensor_margin import capture
from check_protected_mains_output import assess

RESULT = SIM / "grid-bias-hold-rated.json"


def audio_estimate(deck):
    end=1.15
    step=1/128000
    SP.load(deck)
    SP.cmd("option itl4=300")
    SP.cmd("save v(speaker)")
    SP.cmd(f"tran {step} {end} {end-.12} {step}")
    t=np.asarray(SP.vector("time"))
    assert len(t)>100 and t[-1]>=end-1e-8
    samples=end+(np.arange(25600)/256-100)*.001
    wave=np.interp(samples,t,SP.vector("v(speaker)"))
    fundamental=2*abs(np.fft.rfft(wave)[100])/len(wave)
    SP.cmd("destroy all")
    return float(fundamental**2/16)


def rated(v,bases,drives,params,calibration,cache,fingerprint):
    saved=Path(cache)/(fingerprint+"-"+str(v)+".json")
    if saved.exists():
        return json.loads(saved.read_bytes())
    base=bases[v]
    t,w=traces(physical(base,0.),1.2,35e-6,SENSE[:10])
    seeds={k:float(x[-1]) for k,x in w.items()}
    seeds["bias_grid"]=float(w["bias_grid"][t>1.1].min())
    deck=replace_initials(physical(base,HELD[0]),seeds)
    cap="Chold bias_grid 0 8u"
    assert deck.count(cap)==1
    deck=deck.replace(cap,"Rholdbranch bias_grid hold_cap 100000\nChold hold_cap 0 8u")
    deck=deck.replace(".end\n",f".ic v(hold_cap)={seeds['bias_grid']:.12g}\n.end\n")
    drive=drives[v]
    slope=2.35 if params[v]["line"]==.9 else 5.8
    attempts=[]
    for _ in range(4):
        estimate=audio_estimate(driven_deck(deck,drive))
        if attempts:
            prev=attempts[-1]
            local=(estimate-prev["power_W"])/(drive-prev["input_mVpk"])
            if local>.1: slope=local
        attempts.append(dict(input_mVpk=drive,power_W=estimate,window="1.15 s estimate"))
        print("tune",v,round(drive,4),round(estimate,3),flush=True)
        if abs(25-estimate)<.035:
            break
        drive+=(25-estimate)/slope
    for _ in range(3):
        applied=driven_deck(deck,drive)
        settings=dict(params[v],drive_mVpk=drive)
        record=capture(applied,4.8,settings,speaker_check=True,require_power_match=True)
        attempts.append(dict(input_mVpk=drive,window="4.8 s reference procedure",**record["speaker"]))
        print("rated",v,round(drive,4),round(record["speaker"]["power_W"],4),round(record["speaker"]["distortion_pct"],3),flush=True)
        if not record.get("needs_power_match"):
            deck_hash=sha256(applied.encode()).hexdigest()
            rating,=assess([dict(params=settings,trace=record,deck_sha256=deck_hash)],calibration)
            row=dict(mains_V=v,matched=True,attempts=attempts,assessment=rating,sensor_cases=record["results"],
                     base_sha256=sha256(base.encode()).hexdigest(),deck_sha256=deck_hash)
            break
        drive+=(25-record["speaker"]["power_W"])/slope
    else:
        row=dict(mains_V=v,matched=False,attempts=attempts)
    with TemporaryDirectory(dir=cache) as temp:
        f=Path(temp)/"result.json"; f.write_text(json.dumps(row,allow_nan=False));f.replace(saved)
    return row


def main(models, resume):
    previous=SIM/"preamp-winding-restart.json"
    params={round(r["mains_V"]):r["params"] for r in json.loads(previous.read_bytes())["rows"] if r["params"]["preload_ohm"]==96900}
    sources=[SIM/n for n in ("hot-rated-protection.json","hot-rated-protection-nominal-high.json")]
    drives={round(r["mains_V"]):r["attempts"][-1]["input_mVpk"] for p in sources for r in json.loads(p.read_bytes())["rows"]}
    calibration=SIM/"winding-calibration.json"
    deps=[Path(__file__),Path(__file__).with_name("check_grid_bias_hold.py"),Path(__file__).with_name("check_hold_component_faults.py"),
          Path(__file__).with_name("check_winding_sensor_margin.py"),Path(__file__).with_name("check_protected_mains_output.py"),previous,calibration,*sources,*(Path(f) for f in models)]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in deps}
    fingerprint=sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    with TemporaryDirectory() as temp:
        cache=resume or Path(temp)/"cases"
        Path(cache).mkdir(parents=True,exist_ok=True)
        xml=str(Path(temp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        bases=build_bases(models,xml)
        with ProcessPoolExecutor(max_workers=6) as pool:
            rows=list(pool.map(partial(rated,bases=bases,drives=drives,params=params,calibration=json.loads(calibration.read_bytes()),cache=cache,fingerprint=fingerprint), MAINS))
    RESULT.write_text(json.dumps(dict(checkpoint="CB-437",hardware_verified=False,trial=HELD,branch_ohm=100000,source_sha256=hashes,rows=rows),allow_nan=False,indent=1)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs=4);parser.add_argument("--cache",type=Path)
    args=parser.parse_args();main(args.models,args.cache)
