"""Pin the two checked boards. Keep every read in a disposable, private project."""
from contextlib import contextmanager
from hashlib import sha256
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
LAYOUT = HERE.parents[1]
OUT = HERE.parent/"evidence"
CACHE = Path.home()/"Library/Caches/RenegadeEngineering/current"
KPY = Path("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3")
BASENAME = "PowerControl_B.kicad_pcb"
E = LAYOUT/"evidence"
BOARDS = {"B1":LAYOUT/"cad/power"/BASENAME,"review":LAYOUT/"power-review/power"/BASENAME}
CENTERS = {"C29":(184.67,61.50126),"C30":(211.53,61.50126)}
RADIUS = 11.5
PART = "600MXH56MEFCSN22X35"
SOURCE = {"catalog":"https://www.rubycon.co.jp/wp-content/uploads/catalog/aluminum-catalog.pdf#page=7",
          "mounting":"https://www.rubycon.co.jp/wp-content/uploads/catalog-aluminum/MXH.pdf#page=2",
          "sizes":"https://www.rubycon.co.jp/wp-content/uploads/catalog-aluminum/MXH.pdf#page=3"}
sys.path.insert(0,str(LAYOUT/"current"))
from adapter import version,load_board


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_text())


def stamp():
    assert read(E/"power-native.json")["pcb_hash"]==sha(BOARDS["B1"])
    assert read(E/"power-review.json")["board_hash"]==sha(BOARDS["review"])
    assert read(LAYOUT/"clearance/evidence/checks.json")["audit"]["board_hash"]==sha(BOARDS["review"])
    references = [E/"power-native.json",E/"power-review.json",E/"b1-positions.csv",
                  LAYOUT/"clearance/evidence/checks.json",LAYOUT/"capture/grooves.py",LAYOUT/"current/adapter.py",
                  LAYOUT/"can-parts/sources.json"]
    targets = [path.with_suffix(s) for path in BOARDS.values() for s in (".kicad_pcb",".kicad_pro",".kicad_dru")]
    with (E/"b1-positions.csv").open() as f:
        parts = [r[1] for r in csv.reader(f) if r[0]=="power" and r[1] in CENTERS and r[4]==PART]
    assert sorted(parts)==sorted(CENTERS)
    choice = read(LAYOUT/"can-parts/sources.json")
    assert choice["mpn"]==PART and choice["vent"]["url"]==SOURCE["catalog"]
    assert choice["mxh"]["nominal_OD_mm"]+choice["mxh"]["OD_tol_mm"]==2*RADIUS
    for p in BOARDS.values():
        rules = p.with_suffix(".kicad_dru").read_text().splitlines()
        assert any('"bulk through air"' in r and "(min 5.5mm)" in r for r in rules)
        assert any('"bulk along surface"' in r and "(min 8mm)" in r for r in rules)
    return {str(f.relative_to(LAYOUT)):sha(f) for f in [*references,*targets]}


@contextmanager
def private(label):
    original = BOARDS[label]
    start = stamp()
    with TemporaryDirectory(dir=CACHE,prefix="RenegadeSeal-") as folder:
        root = Path(folder)
        copy = root/BASENAME
        for s in (".kicad_pcb",".kicad_pro",".kicad_dru"):
            shutil.copyfile(original.with_suffix(s),copy.with_suffix(s))
        assert sha(copy)==sha(original)
        run = subprocess.run([str(KPY),"-B",str(HERE/"seal_kicad.py"),str(copy)],
                             text=True,capture_output=True)
        if run.returncode:
            raise RuntimeError(f"KiCad exit {run.returncode}, {run.stdout} {run.stderr}")
        native = read(root/"polygons.json")
        native["exit"] = run.returncode
        native["wx_notice"] = "create wxApp before calling" in run.stderr
        assert native["version"]=="10.0.6" and sha(copy)==sha(original)
        yield load_board(copy),native
        assert sha(copy)==sha(original) and stamp()==start

