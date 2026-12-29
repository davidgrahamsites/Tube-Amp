"""Report unsuppressed trial errors after a native zone refill in a fresh sibling."""
import sys
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
from fit_native import BOARD, D, L, read
from fit import build

def trial(cli):
    with TemporaryDirectory(prefix=".fit-power-", dir=L) as s:
        root = Path(s)
        build(root)
        dest = root / "trial.json"
        command = [cli, "pcb", "drc", "--all-track-errors", "--severity-all", "--format", "json",
                   "--refill-zones", "--save-board", "--schematic-parity", "-o", dest, root / BOARD]
        print("trial.py native refill and DRC", flush=True)
        subprocess.run(command, check=True)
        report = read(dest)
        for key in ("violations", "unconnected_items", "schematic_parity"):
            violations = report.get(key, [])
            print(key, len(violations))
            for v in violations[:48]:
                print(v["type"], v["description"][:144], " ".join(
                      f'{i["description"][:60]} {i["pos"]["x"]},{i["pos"]["y"]}'
                      for i in v["items"]))

if __name__ == "__main__":
    trial(sys.argv[1])
