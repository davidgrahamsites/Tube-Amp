"""Compare the two copper-only rectifier legs at matching resolution. No plane work."""
import argparse
from contextlib import nullcontext
from math import isclose
import os
from pathlib import Path
for key in ("VECLIB_MAXIMUM_THREADS","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key] = "1"

from spread_transfer import BASE, CHECK, PARENT, RESULT, read, sha, finish, load_board, version
from spread_build import CACHE, build, save
from losses import summarize
from ports import response


def compare(path,receipt):
    assert path.resolve().is_relative_to(CACHE.resolve()) and sha(path)==receipt["audit"]["board_hash"]
    base = read(PARENT/"copper.json")
    status = read(RESULT/"thermal-inputs.json")
    assert base["target"]==BASE==status["mating_source"]
    assert base["loopviz"]==version()==status["revision"]
    assert status["pcb_hash"]==sha(path) and "HV_A" not in status["changes_since_mating"]
    model = finish(load_board(path))
    ref = read(RESULT/"branch-changes.json")["groups"]
    rows = []
    for prior in base["trial"]:
        h = prior["step_mm"]
        inputs = prior["ports"]
        changed = {"HV_A":inputs["HV_A"]}
        for n in ("HV_B","HV_MID_A","HV_MID_B","B_RECT"):
            if n=="B_RECT" and h==.10:
                data = read(RESULT/"power-ports.json")["groups"][n]
            else:
                labels = [inputs[n]["anchor"],*inputs[n]["sinks"]]
                print("spread_legs.py",h,n,flush=True)
                data,_ = response(model,n,labels,h)
            assert data["grid_mm"]==h and data["residual"]<1.e-6
            if h==.10:
                for i,name in enumerate(data["sinks"]):
                    match = next(a for a in ref[n]["paths"] if a["sink"]==name)
                    assert isclose(match["reduced"]["mohm"],data["terminal_ohm"][i][i]*1000,rel_tol=1.e-5)
            changed[n] = data
        rows.append(dict(step_mm=h, mating=prior["legs"], spread=summarize(changed), ports=changed))
    assert [r["step_mm"] for r in rows]==[.10,.075]
    return dict(pcb_hash=sha(path), mating_copper=sha(PARENT/"copper.json"),
                source=sha(RESULT/"thermal-inputs.json"), temp_C=base["temp_C"],
                widths=base["trace_width_fraction"], rows=rows, release=False,hardware_verified=False)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    cli.add_argument("--checked-board",type=Path)
    args = cli.parse_args()
    obtain = nullcontext((args.checked_board,read(CHECK))) if args.checked_board else build(False)
    with obtain as (path,receipt):
        results = compare(path,receipt)
    out = RESULT/"legs.json"
    if args.record:
        save(out,results)
    import json
    assert read(out)==json.loads(json.dumps(results))
    for entry in results["rows"]:
        print(entry["step_mm"],entry["spread"])

