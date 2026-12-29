"""Check whether the high-line clean-channel collapse persists after settling."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_split_heater_drive import amp, drive_case


def late(job):
    inputs, ramp = job
    return dict(consistent_ic=ramp,ramp=ramp,
                **drive_case((inputs,144),consistent_ic=ramp,ramp=ramp,stop=4.8))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic')
    parser.add_argument('diode')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [(((args.sic,args.diode),xml,f'high_clean_200_ramp{int(ramp)}',1,1.1,200),ramp)
                for ramp in (False,True)]
        with ProcessPoolExecutor(max_workers=2) as pool:
            rows = list(pool.map(late,jobs))
    output = amp.AMP/'simulation/heater-clean-recovery.json'
    output.write_text(json.dumps(dict(checkpoint='CB-239',rows=rows,hardware_verified=False),indent=1)+'\n')
