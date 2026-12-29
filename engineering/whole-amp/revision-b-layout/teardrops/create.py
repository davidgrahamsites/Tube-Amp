"""Derive the B1-T review projects once. Never overwrite an existing revision."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'build-review'))
from native_jobs import BASE, BOARDS, CLI, receipt

KPY = '/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3'

def create():
    receipt()
    target = BASE.with_name('teardrop-review')
    if target.exists() or not __debug__:
        raise SystemExit('Use a clean working tree without an existing B1-T. Keep Python checks on.')
    shutil.copytree(BASE, target, ignore=shutil.ignore_patterns('*.kicad_prl','~*','*.lck','*-backups','.DS_Store'))
    with TemporaryDirectory(prefix='fb519-') as tmp:
        for name, stem in BOARDS.items():
            pcb = target / name / (stem+'.kicad_pcb')
            subprocess.run([KPY,'-B',str(HERE/'native.py'),str(pcb),
                            str(HERE/'evidence'/(name+'-selection.json'))], check=True)
            report = Path(tmp)/(name+'.json')
            subprocess.run([CLI,'pcb','drc','--refill-zones','--save-board','--all-track-errors',
                            '--severity-all','--schematic-parity','--format','json','-o',str(report),str(pcb)],check=True)
            # KiCad writes upgraded project defaults even on a board-only save.
            shutil.copyfile(BASE/name/(stem+'.kicad_pro'), pcb.with_suffix('.kicad_pro'))
            pcb.with_suffix('.kicad_prl').unlink(missing_ok=True)
            drc = json.loads(report.read_bytes())
            assert not any(drc[k] for k in ('violations','unconnected_items','schematic_parity','ignored_checks')), drc['violations'][:1]
            print(name,pcb.read_text().count('(type padvia)'), 'native shapes', flush=True)
    receipt()

if __name__ == '__main__':
    create()
