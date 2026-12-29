"""Supervise one Main solve using the existing macOS pressure and process-family checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE.parent/"evidence"
CACHE = Path.home()/"Library/Caches/RenegadeEngineering/current"
SAFETY = HERE.parents[1]/"clearance/factory"
sys.path.insert(0,str(SAFETY))
from hv_guard import inspect_memory,stop,blocked,LIMITS,THREADS,sha

TARGET = "90d03d2568bcf7835d53973fff4777e5dd72786807d3fdb926702aa3d55a391a"
PLANE = "main-plane.json"
RECEIPT = "ground-run.json"


def interrupt(number,frame):
    raise SystemExit(128+number)


def run(board,record=False,check=False):
    assert __debug__ and board.resolve().is_relative_to(CACHE.resolve()) and sha(board)==TARGET
    assert os.nice(0)>=18 and all(os.environ.get(k)=="1" for k in THREADS)
    start = inspect_memory()
    print("vent_guard.py  /  checked",TARGET,start,flush=True)
    if check:
        assert blocked(start,dict(start,free_pct=19)) and blocked(start,dict(start,family_MiB=14336))
        assert blocked(start,dict(start,swap_MiB=start["swap_MiB"]+129))
        print("Dry check. No network constructed.")
        return
    assert start["free_pct"]>=LIMITS["start_free_pct"] and start["swap_MiB"]<LIMITS["start_swap_MiB"]
    if record:
        assert not any((OUT/f).exists() for f in (PLANE,RECEIPT))
    env = dict(os.environ,PYTHONDONTWRITEBYTECODE="1",RENEGADE_MAIN_GUARD=str(os.getpid()))
    worker = HERE/"vent_plane.py"
    tick = monotonic()
    peak,worst,low = 0.,start["swap_MiB"],start["free_pct"]
    last = 0.
    with TemporaryDirectory(dir=CACHE,prefix="MainVentPlane-") as tmp:
        folder = Path(tmp)
        command = [sys.executable,"-B",str(worker),str(board),str(folder)]
        with (folder/"log").open("w") as log, subprocess.Popen(
                command,start_new_session=True,env=env,stdout=log,stderr=subprocess.STDOUT) as child:
            try:
                while child.poll() is None:
                    now = inspect_memory(child.pid)
                    peak = max(peak,now["family_MiB"])
                    worst = max(worst,now["swap_MiB"])
                    low = min(low,now["free_pct"])
                    if blocked(start,now):
                        raise RuntimeError(f"Stopped on memory pressure {now}")
                    if monotonic()-last>25:
                        print("vent_guard.py  /  memory",now,"peak MiB",peak,flush=True)
                        last = monotonic()
                    try:
                        child.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                stop(child)
        messages = (folder/"log").read_text()
        print(messages,flush=True)
        if child.returncode:
            raise subprocess.CalledProcessError(child.returncode,command)
        end = inspect_memory()
        assert not blocked(start,end)
        result = json.loads((folder/PLANE).read_text())
        assert sha(board)==result["pcb_hash"]==TARGET and result["group"]["residual"]<1.e-6
        receipt = dict(board=TARGET,plane_sha256=sha(folder/PLANE),guard=sha(Path(__file__)),worker=sha(worker),
            pressure_reader=sha(SAFETY/"hv_guard.py"),limits=LIMITS,nice=os.nice(0),start=start,end=end,
            sampled_min_free_pct=low,sampled_peak_swap_MiB=worst,sampled_peak_family_MiB=peak,
            elapsed_s=round(monotonic()-tick,2),exit=child.returncode,log=messages.splitlines(),
            hardware_verified=False,release=False)
        (folder/RECEIPT).write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
        if record:
            for name in (PLANE,RECEIPT):
                with (folder/name).open("rb") as source,(OUT/name).open("xb") as dest:
                    shutil.copyfileobj(source,dest)
        assert sha(OUT/PLANE)==receipt["plane_sha256"]
        print("vent_guard.py  /  finished",peak,"MiB",end,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate",type=Path,required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--record",action="store_true")
    args = parser.parse_args()
    for sig in (signal.SIGHUP,signal.SIGTERM):
        signal.signal(sig,interrupt)
    run(args.candidate,args.record,args.check)

