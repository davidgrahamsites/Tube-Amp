"""Separate rail initial conditions from drive attack and compare late audio windows."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_split_heater_drive import amp, drive_case


def settle(job):
    inputs, initial, ramp = job
    row = drive_case((inputs,144),consistent_ic=initial,ramp=ramp,stop=4.8)
    return dict(consistent_initial_rails=initial,ramped_input=ramp,**row)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic')
    parser.add_argument('diode')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [(((args.sic,args.diode),xml,f'nom_drive_ic{int(ic)}_ramp{int(ramp)}',2,1.,.63),ic,ramp)
                for ic in (False,True) for ramp in (False,True)]
        with ProcessPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(settle,jobs))
    output = amp.AMP / 'simulation/split-heater-settling.json'
    output.write_text(json.dumps(dict(checkpoint='CB-235',rows=results,hardware_verified=False),indent=1)+'\n')
