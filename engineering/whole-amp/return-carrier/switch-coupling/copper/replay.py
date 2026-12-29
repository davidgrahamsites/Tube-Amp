"""Recheck the two copper islands on T05-K and the four on B1. Run with the Hertzon Python interpreter."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path,help='Renegade project root')
    parser.add_argument('destination',type=Path,help='Folder for the two evidence files')
    parser.add_argument('--kicad-cli',type=Path,default=Path('/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'))
    args=parser.parse_args()
    source=args.project.resolve()
    boards=source/'engineering/whole-amp'
    jobs={boards/'revision-b-layout/mated-review/power/PowerControl_B.kicad_pcb':'In1.Cu,In3.Cu,In4.Cu,In6.Cu',
          boards/'return-carrier/revision-k/board/T05_Return.kicad_pcb':'In3.Cu,In4.Cu'}
    def digests():
        return [hashlib.sha256(b.read_bytes()).hexdigest() for b in jobs]
    original=digests()
    with tempfile.TemporaryDirectory(prefix='copper-check-') as working:
        folder=Path(working)
        out=folder/'generated'
        out.mkdir()
        (out/"kicad-version.txt").write_text(subprocess.check_output([args.kicad_cli,"version"],text=True))
        for board,layers in jobs.items():
            subprocess.run([args.kicad_cli,'pcb','export','gerbers','--no-protel-ext','--precision','6','--layers',layers,'-o',str(out)+os.sep,board],cwd=folder,check=True)
        for script in ['inspect_copper.py','compare_plots.py','compare_arcs.py','summarize.py']:
            subprocess.run([sys.executable,'-B',Path(__file__).resolve().parent/script,source],cwd=folder,check=True)
        if original != digests():
            raise RuntimeError('Source board hash changed during the run.')
        args.destination.mkdir(exist_ok=True,parents=True)
        for artifact in ['boundary-detail.svg','boundary-check.json']:
            shutil.copyfile(out/artifact,args.destination/artifact)

if __name__=='__main__':
    main()
