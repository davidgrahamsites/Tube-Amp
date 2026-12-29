"""Stage only verified review inputs. Discard all temporary files even after failed checks."""
from contextlib import contextmanager
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import json,os,re,subprocess

HERE=Path(__file__).resolve().parent
L=HERE.parent
ROOT=L.parents[2]
SOURCE=L/'power-review'
PCB=Path('power/PowerControl_B.kicad_pcb')
META=L/'evidence/power-review.json'
CACHE=Path.home()/'Library/Caches/RenegadeEngineering/current/can-offset'
CLI=Path('/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'


def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()


def guard():
    if not __debug__:raise RuntimeError('Use assertions')
    if any(p.name.endswith(('.lck','.lock'))for p in SOURCE.rglob('*')):
        raise RuntimeError('Power project is in use. Leave it untouched.')
    record=read(META)
    allowed=record['candidate']
    assert not record['release'] and not record['operation_authorized'] and not record['hardware_verified']
    assert len(allowed)==67 and allowed[str(PCB)]==record['board_hash']
    for name,h in allowed.items():
        path=SOURCE/name
        assert path.resolve().is_relative_to(SOURCE) and not path.is_symlink() and digest(path)==h
    return record


@contextmanager
def stage():
    record=guard()
    assert subprocess.check_output([CLI,'version'],text=True).strip()==record['kicad']=='10.0.6'
    CACHE.mkdir(parents=True,exist_ok=True)
    used=set(re.findall(r'\n\t\(footprint "([^"]+)"',(SOURCE/PCB).read_text()))
    with TemporaryDirectory(prefix='fit-',dir=CACHE)as temp:
        base=Path(temp)
        out=base/SOURCE.relative_to(ROOT)
        def duplicate(path):
            dest=base/path.relative_to(ROOT)
            assert dest.resolve().is_relative_to(base) and not path.is_symlink() and path.resolve().is_relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(path.read_bytes())
        for name in record['candidate']:duplicate(SOURCE/name)
        external={}
        for name in record['libraries']:
            path=ROOT/name
            if path.is_relative_to(SOURCE):continue
            if path.is_dir():
                folder=base/name
                folder.mkdir(parents=True,exist_ok=True)
                matches={path/(f.split(':')[1]+'.kicad_mod')for f in used if f.startswith(path.stem+':')}
            else:matches={path}
            for f in matches:
                external[str(f.relative_to(ROOT))]=digest(f)
                duplicate(f)
        assert guard()==record
        assert all(digest(out/name)==h for name,h in record['candidate'].items())
        try:yield out,record,external
        finally:
            assert guard()==record
            assert all(digest(ROOT/name)==h for name,h in external.items())
    assert not base.exists()


def run_drc(out):
    target=out/PCB
    assert target.resolve().is_relative_to(CACHE)
    path=out/'drc.json'
    args=[CLI,'pcb','drc','--all-track-errors','--schematic-parity','--severity-all',
          '--refill-zones','--save-board','--exit-code-violations','--format','json','-o',path,target]
    run=subprocess.run(args,capture_output=True,text=True,timeout=180)
    if run.returncode not in (0,5) or not path.is_file():
        raise RuntimeError((run.returncode,run.stdout,run.stderr))
    d=read(path)
    assert (run.returncode==0)==(not any(d[k]for k in ('violations','unconnected_items','schematic_parity')))
    assert d['ignored_checks']==[] and set(d['included_severities'])=={'warning','error','exclusion'}
    return run.returncode,d
