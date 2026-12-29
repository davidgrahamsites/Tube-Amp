"""Compare the two visible page 15 renderings. Keep receipts only, with no PDF export."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import subprocess
import sys

from fit_native import SRC, OUT, BOARD, LOGIC, EVIDENCE, L, sha, read, OLD, NEW


def view(cli, root, target):
    target.mkdir()
    page = root / BOARD.with_suffix(".kicad_sch")
    cmd = [cli, "sch", "export", "svg", "-o", target, page]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    svg, = list(target.glob("*-15*regulator and filter.svg"))
    raw = svg.read_text()
    assert all(k in raw for k in ("R803", "R804", "8.2"))
    image = subprocess.check_output(["rsvg-convert", "--width", "2000", str(svg)])
    for file in target.glob("*.svg"):
        file.unlink()
    return hashlib.sha256(image).hexdigest()


def review(cli):
    prior = (SRC / LOGIC).read_text()
    current = (OUT / LOGIC).read_text()
    assert prior.replace(OLD, NEW) == current and prior.count(OLD) == 3
    with TemporaryDirectory(dir=L, prefix=".fit-power-") as folder:
        old = view(cli, SRC, Path(folder) / "old")
        new = view(cli, OUT, Path(folder) / "new")
        assert old == new, (old, new)
    return dict(candidate=sha(OUT / BOARD), prior=sha(SRC / LOGIC), current=sha(OUT / LOGIC),
                equal_rasters_at_2000_px=True, raster_hash=old, page=15, changed_footprint_fields=3,
                release=False, hardware_verified=False, operation_authorized=False)


if __name__ == "__main__":
    assert __debug__ and sys.argv[2:] in (["--check"], ["--write"])
    result = review(sys.argv[1])
    target = EVIDENCE / "page.json"
    if sys.argv[2] == "--write":
        target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    assert read(target) == result
    print("page.py", result["raster_hash"], "identical page 15")

