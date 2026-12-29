"""Test one-cycle severe and one-second time-weighted winding protection."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path

from check_playing_bursts import amp,test


def check(item):
    job, fault = item
    return dict(rectifier=fault or 'intact',**test(job,cycle_matched=True,open_rectifier=fault))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ('sic','diode','bav'):
        parser.add_argument(n)
    args=parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[]
        for mains in (120,220):
            for w,period,count,fault in [(.20,1.,1,None),(.10,.20,6,None),(1.2,2.,1,None),
                                         (.2,1.,1,'upper'),(.2,1.,1,'lower')]:
                name=f'{mains}_{w}_{count}_{fault or "intact"}'
                base=((args.sic,args.diode),xml,args.bav,name,mains,1.1,100.,False,None)
                jobs.append(((base,w,period,count),fault))
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(check,jobs))
    (amp.AMP/'simulation/winding-trip-cycles.json').write_text(json.dumps(dict(checkpoint='CB-256',
        thresholds_A=dict(one_cycle=.450,thermal_proxy=.260),thermal_tau_s=1.,threshold_fraction=.05,
        hardware_verified=False,rows=rows),indent=1)+'\n')
