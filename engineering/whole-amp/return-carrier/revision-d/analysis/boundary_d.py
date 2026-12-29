"""Read the exact T05-D field inputs without importing the geometry solver."""
from pathlib import Path
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
TIMING=ROOT.parents[1]/'timing'
BOARD=ROOT.parent/'board/T05_Return.kicad_pcb'
E=ROOT/'evidence'
FIELDS=E/'fields.json'


def scope():
    files=[TIMING/f for f in ('matrix.py','charge.py','copper.py')]
    files.extend([ROOT/'model_d.py',BOARD])
    return {p.name:sha256(p.read_bytes()).hexdigest() for p in files}
