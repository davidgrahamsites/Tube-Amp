"""Compare cooler screen ceilings with bias and the loaded 25 W requirement."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_screen_ceiling import amp, simulate


def run(job):
    args,trim=job
    try:
        return {**simulate(args,trim=trim),'trim_ohm':trim}
    except (ValueError,AssertionError) as error:
        return dict(ceiling_V=args[2],case=args[3],trim_ohm=trim,unresolved=str(error)[-1000:])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    args=parser.parse_args()
    jobs=[]
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        for ceiling,trim,low_drive in [(375,25000,8.25),(385,25000,8.25),(375,16577.1484375,7.79)]:
            for case,line,drive,duration,steps in [('low_near_25W',.9,low_drive,2.4,128),
                     ('high_idle',1.1,0,1.6,96),('nominal_idle',1.,0,1.6,96),
                     ('high_200mV',1.1,200,1.6,160)]:
                jobs.append((((args.sic,args.diode),xml,ceiling,case,line,drive,duration,steps),trim))
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(run,jobs))
    result=dict(checkpoint='CB-222',screen_ohm=2200,rows=rows,physical_series_device_selected=False)
    (amp.AMP/'simulation/screen-bias-window.json').write_text(json.dumps(result,indent=1)+'\n')
