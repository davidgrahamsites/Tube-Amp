"""Keep the large trial serial and stop on fresh swap pressure."""
import os
from pathlib import Path
import re
import subprocess
import sys


def health():
    pressure = subprocess.check_output(["memory_pressure","-Q"], text=True)
    swap = subprocess.check_output(["sysctl","vm.swapusage"], text=True)
    free = int(re.search(r"free percentage: (\d+)%",pressure)[1])
    used = float(re.search(r"used = ([\d.]+)M",swap)[1])
    return free, used


if __name__ == "__main__":
    free, start = health()
    assert free >= 45 and start < 1024,(free,start)
    print("serial.py  /  memory free",free,"%  swap",start,"MiB",flush=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
                 "NUMEXPR_MAX_THREADS","VECLIB_MAXIMUM_THREADS"):
        env[name] = "1"
    cmd = [sys.executable,"-B",str(Path(__file__).with_name("thermal.py")),*sys.argv[1:]]
    with subprocess.Popen(cmd,env=env) as child:
        while child.poll() is None:
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                free, used = health()
                if used > start+128 or free < 18:
                    print("serial.py  /  stop on memory pressure",free,used,flush=True)
                    child.terminate()
                    break
        status = child.wait()
    print("serial.py  /  exit",status,"memory",health(),flush=True)
    sys.exit(status)

