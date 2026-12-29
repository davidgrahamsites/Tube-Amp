"""Guard one single-thread, low-priority, 0.075 mm Power ground solve on macOS."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

HERE = Path(__file__).resolve().parent
OUT = HERE.parent/"evidence"
CACHE = Path.home()/"Library/Caches/RenegadeEngineering/current"
TARGET = "power-plane.json"
RECEIPT = "ground-run.json"
THREADS = ("VECLIB_MAXIMUM_THREADS","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS",
           "MKL_NUM_THREADS","NUMEXPR_MAX_THREADS")
LIMITS = dict(start_free_pct=50, stop_free_pct=20, start_swap_MiB=1024,
              swap_growth_MiB=128, preferred_family_MiB=10240, stop_family_MiB=14336)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_memory(leader=0):
    pressure = subprocess.check_output(["memory_pressure","-Q"],text=True)
    swap = subprocess.check_output(["sysctl","vm.swapusage"],text=True)
    free = int(re.search(r"free percentage: (\d+)%",pressure)[1])
    used = float(re.search(r"used = ([\d.]+)M",swap)[1])
    # Include the supervisor, child session, and descendants. Only request numeric columns.
    snapshot = subprocess.check_output(["ps","-axo","pid=,ppid=,pgid=,rss="],text=True)
    rows = [tuple(map(int,s.split())) for s in snapshot.splitlines() if s.strip()]
    family = {os.getpid()}
    if leader:
        family.add(leader)
        family.update(pid for pid,parent,group,rss in rows if group==leader)
    while True:
        size = len(family)
        family.update(pid for pid,parent,group,rss in rows if parent in family)
        if len(family)==size:
            break
    rss = sum(r for pid,parent,group,r in rows if pid in family)
    assert rss>0
    return dict(free_pct=free,swap_MiB=used,family_MiB=round(rss/1024,2))


def blocked(start,now):
    return (now["free_pct"]<LIMITS["stop_free_pct"] or
            now["swap_MiB"]-start["swap_MiB"]>LIMITS["swap_growth_MiB"] or
            now["family_MiB"]>=LIMITS["stop_family_MiB"])


def stop(child):
    if child.poll() is None:
        os.killpg(child.pid,signal.SIGTERM)
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid,signal.SIGKILL)
            child.wait()


def guarded(path,folder,start):
    env = dict(os.environ,PYTHONDONTWRITEBYTECODE="1",RENEGADE_HV_GUARD=str(os.getpid()))
    env.update({k:"1" for k in THREADS})
    cmd = [sys.executable,"-B",str(HERE/"hv_plane.py"),str(path),str(folder)]
    t0 = monotonic()
    low,peak,worst = start["free_pct"],0.,start["swap_MiB"]
    last = 0
    with (folder/"log").open("w") as log, \
         subprocess.Popen(cmd,start_new_session=True,env=env,stdout=log,stderr=subprocess.STDOUT) as child:
        try:
            while child.poll() is None:
                now = inspect_memory(child.pid)
                low = min(low,now["free_pct"])
                peak = max(peak,now["family_MiB"])
                worst = max(worst,now["swap_MiB"])
                if blocked(start,now):
                    raise RuntimeError(f"Stopped for memory pressure {now}")
                if monotonic()-last>20:
                    print("hv_guard.py  /  active",now,"peak MiB",peak,flush=True)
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
        raise subprocess.CalledProcessError(child.returncode,cmd)
    end = inspect_memory()
    assert not blocked(start,end)
    data = json.loads((folder/TARGET).read_text())
    model = data["group"]
    assert data["pcb_hash"]==sha(path) and model["full_plane"] and model["residual"]<1.e-6
    receipt = dict(board=data["pcb_hash"],plane_sha256=sha(folder/TARGET),guard=sha(Path(__file__)),
          worker=sha(HERE/"hv_plane.py"),limit=LIMITS,nice=os.nice(0),start=start,end=end,
          sampled_min_free_pct=low,sampled_peak_swap_MiB=worst,sampled_peak_family_MiB=peak,
          elapsed_s=round(monotonic()-t0,2),exit=child.returncode,log=messages.splitlines(),
          hardware_verified=False,release=False)
    (folder/RECEIPT).write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    return receipt


def run(path,record=False,check=False):
    assert __debug__ and not sys.flags.optimize
    assert path.is_file() and path.resolve().is_relative_to(CACHE.resolve())
    assert sha(path)==json.loads((OUT/"checks.json").read_text())["audit"]["board_hash"]
    assert os.nice(0)>=18 and all(os.environ.get(k)=="1" for k in THREADS)
    start = inspect_memory()
    print("hv_guard.py  /  before",start,"board",sha(path),flush=True)
    if check:
        assert blocked(start,dict(start,family_MiB=14336))
        assert blocked(start,dict(start,free_pct=19)) and blocked(start,dict(start,swap_MiB=start["swap_MiB"]+129))
        print("Dry check. No network constructed.")
        return
    assert start["free_pct"]>=LIMITS["start_free_pct"] and start["swap_MiB"]<LIMITS["start_swap_MiB"]
    if record:
        assert not (OUT/TARGET).exists() and not (OUT/RECEIPT).exists()
    with TemporaryDirectory(prefix="RenegadeHVGround-",dir=CACHE) as temp:
        folder = Path(temp)
        result = guarded(path,folder,start)
        if record:
            for name in (TARGET,RECEIPT):
                with (OUT/name).open("xb") as dest, (folder/name).open("rb") as source:
                    shutil.copyfileobj(source,dest)
        assert sha(OUT/TARGET)==result["plane_sha256"]
        print("hv_guard.py  /  checked",result["sampled_peak_family_MiB"],"MiB",result["end"])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate",type=Path,required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--record",action="store_true")
    args = parser.parse_args()
    def interrupt(number,frame):
        raise SystemExit(128+number)
    for number in (signal.SIGHUP,signal.SIGTERM):
        signal.signal(number,interrupt)
    run(args.candidate,args.record,args.check)

