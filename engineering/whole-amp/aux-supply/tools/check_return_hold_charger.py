"""Apply the proposed local 5 V branch at its actual raw-positive source."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import subprocess
import sys
from tempfile import gettempdir
from unittest.mock import patch

import screen_envelope
from hashlib import sha256
import json

from check_return_mode_feed import trial_manifest
from check_return_protection_margin import revised
from check_return_protection_feed import RESULTS, summarize

# raw positive A per scenario, raw W at each of the two separate 18 V gate supplies
GROUPS = {"running":(.010,.120), "minimum_loading":(0.,0.), "empty_capacitor":(.034,.120)}
UNHELD_SENSE_A = .00015


def evaluate_index(group, index, method, precision):
    old=json.loads((RESULTS/"return-protection-margin.json").read_text())
    audio=old["groups"]["allocated"][0]["audio_A"]
    case=trial_manifest()[3]["mode_load"][index]
    amps,watts=GROUPS[group]
    original=screen_envelope.spice.load

    def apply_precision(deck):
        tight="reltol=1e-9 abstol=1e-13 vntol=1e-10"
        assert deck.count(tight)==1
        settings={"standard":"reltol=1e-7 abstol=1e-11 vntol=1e-8","refined":"reltol=1e-8 abstol=1e-12 vntol=1e-9","tight":tight}
        return original(deck.replace(tight,settings[precision]))

    with patch.object(screen_envelope.spice,"load",apply_precision):
        row=revised(case,audio,watts,method,held_A=UNHELD_SENSE_A,raw_positive_A=amps)
    row.update(new_raw_control_A=amps,precision=precision)
    return row


def trial(group,index, method="gear"):
    # Isolate native integrator timeouts. Persist a finished row before moving
    # to the next case so another integration cannot discard completed work.
    dependency=(Path(__file__).read_bytes()+(RESULTS/"return-protection-margin.json").read_bytes())
    for name in ("check_return_protection_feed.py","check_return_protection_margin.py","screen_envelope.py"):
        dependency+=Path(__file__).with_name(name).read_bytes()
    cache=Path(gettempdir())/"renegade-cb408"/sha256(dependency).hexdigest()
    cache.mkdir(parents=True,exist_ok=True)
    target=cache/f"{group}-{index}-{method}.json"
    if target.exists():
        return json.loads(target.read_text())
    failures=[]
    for precision in ("standard","refined","tight"):
        cmd=[sys.executable,__file__,"--row",group,str(index),method,precision]
        try:
            p=subprocess.run(cmd,text=True,capture_output=True,timeout=55)
        except subprocess.TimeoutExpired:
            failures.append(precision+" exceeded 55 s")
            continue
        if p.returncode:
            failures.append(precision+" "+p.stderr[-320:])
            continue
        row=json.loads(p.stdout)
        if failures:
            row["earlier_integration_attempts"]=failures
        target.write_text(json.dumps(row,allow_nan=False))
        return row
    raise RuntimeError(f"{group} row {index} {method}: {failures}")



def main():
    source=RESULTS/"return-protection-margin.json"
    old=json.loads(source.read_text())
    cases=trial_manifest()[3]["mode_load"]
    audio=old["groups"]["allocated"][0]["audio_A"]
    groups={k:[None]*len(cases) for k in GROUPS}
    cross=[]
    with ThreadPoolExecutor(max_workers=7) as pool:
        fs={pool.submit(trial,name,i):(name,i) for name in GROUPS
            for i,c in enumerate(cases)}
        for n,f in enumerate(as_completed(fs),1):
            key,i=fs[f]
            row=f.result()
            # Independent comparison with the CB-403 raw branch and actual regulator loading.
            reference=old["groups"]["zero_gate_input" if key=="minimum_loading" else "allocated"][i]
            assert abs(row["load_A"]["IP"]-reference["load_A"]["IP"]-GROUPS[key][0]-UNHELD_SENSE_A+.007)<1e-6
            assert abs(row["load_A"]["IN"]-reference["load_A"]["IN"])<1e-6
            groups[key][i]=row
            if n%24==0:
                print(f"{n}/{3*len(cases)} finished, {sum(r['passed'] for rows in groups.values() for r in rows if r)} passed",flush=True)
        for key,rows in groups.items():
            low=min(range(len(rows)),key=lambda i:rows[i]["positive_range_V"][0])
            hot=max(range(len(rows)),key=lambda i:max(rows[i]["junction_C"].values()))
            for i in sorted({low,hot}):
                base=rows[i]
                method="trap_half" if base["integration"]=="gear" else "gear"
                row=trial(key,i,method)
                assert abs(row["U4_min_V"]-base["U4_min_V"])<.005
                assert max(abs(v-base["junction_C"][k]) for k,v in row["junction_C"].items())<.01
                assert row["checks"]==base["checks"] and row["integration"]!=base["integration"]
                cross.append(dict(group=key,index=i,row=row))
    out=dict(checkpoint="CB-408",hardware_verified=False,source_sha256=sha256(source.read_bytes()).hexdigest(),
             amperes_and_gate_watts=GROUPS,unheld_sense_A=UNHELD_SENSE_A,groups=groups,
             summaries={k:summarize(v) for k,v in groups.items()},integration_checks=cross,
             scope="CB-403 feed/sinks retained. Additional detector load is taken from board raw positive. The only added U5 load is the unheld-5 V sense divider. 34 mA covers 27 V across an empty capacitor through 820 ohms minus 1% and zero diode drop. Constant-load extremes, no rectifier inrush or time-resolved shared startup claim.")
    (RESULTS/"return-hold-charger.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(json.dumps(out["summaries"]),flush=True)


if __name__=="__main__":
    if sys.argv[1:2]==["--row"]:
        print(json.dumps(evaluate_index(sys.argv[2],int(sys.argv[3]),sys.argv[4],sys.argv[5]),allow_nan=False))
    else:
        main()
