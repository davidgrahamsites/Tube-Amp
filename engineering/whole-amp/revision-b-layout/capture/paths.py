"""One set of paths for the three active electric projects."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess

BASE=Path(__file__).resolve().parents[1]
W=BASE.parent
R=W/'revision-b'
OLD=W/'three-board-layout'
E=BASE/'evidence'
CAD=BASE/'cad'
NAMES={'main':'Main_B','power':'PowerControl_B','reverb':'Reverb_B'}
SUITE=Path('/Applications/KiCad/KiCad.app/Contents')
KICAD=os.getenv('KICAD_CLI') or shutil.which('kicad-cli') or str(SUITE/'MacOS/kicad-cli')
LIB=Path(os.getenv('KICAD10_FOOTPRINT_DIR',SUITE/'SharedSupport/footprints'))
CUSTOM='Renegade_B1'
TRIAL=CAD/'library'/(CUSTOM+'.pretty')


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=1,allow_nan=False)+'\n')


def pcb(board,suffix='.kicad_pcb'):
    return CAD/board/(NAMES[board]+suffix)


def cli(*args):
    out=subprocess.run([KICAD,*map(str,args)],capture_output=True,text=True)
    if out.returncode:
        raise RuntimeError((args,out.stdout[-1200:],out.stderr[-1200:]))
    return out.stdout


def library(key):
    return {'Renegade_B':R/'cad/library/Renegade_B.pretty',
            'Renegade_Selected':W.parent/'component-selection/footprints/Renegade_Selected.pretty',
            'Renegade_Trial':OLD/'packages/Renegade_Trial.pretty',
            'Renegade_Whole':W/'libraries/Renegade_Whole.pretty',
            CUSTOM:TRIAL}.get(key,LIB/(key+'.pretty'))


def footprint(full):
    name,part=full.split(':',1)
    f=library(name)/(part+'.kicad_mod')
    if not f.exists():
        raise FileNotFoundError(f)
    return f
