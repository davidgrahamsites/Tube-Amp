"""Open or short one component of a single EL34 cathode-limiting branch."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_cathode_current_limit import amp, simulate


def check(job):
    base,bav,side,state = job
    row = simulate((base,bav,1.5,.125,True),branch_fault=(side,state))
    if 'simulation' in row and state == 'open':
        # No current flows through the removed limiter. Its virtual power probe
        # still evaluates the nominal characteristic and must not be reported.
        for window in ('prior','final'):
            del row['simulation'][window]['power_'+side.lower()]
    return dict(side=side,fault=state,**row)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for model in ('sic','diode','bav'):
        parser.add_argument(model)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        cases = [('A','short',200),('B','short',200),('A','short',1000),('B','short',1000),
                 ('B','open',1000),('B','cap_open',1000)]
        jobs = [(((args.sic,args.diode),xml,f'{side}_{state}_{drive}mV',1.1,drive,0,128),
                 args.bav,side,state) for side,state,drive in cases]
        with ProcessPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(check,jobs))
    dest = amp.AMP / 'simulation/cathode-limit-faults.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-234',short_ohm=.01,rows=results,
                                    hardware_verified=False),indent=1)+'\n')
