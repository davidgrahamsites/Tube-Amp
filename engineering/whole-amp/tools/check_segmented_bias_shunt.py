"""Check the idle consequence of one short in a lower-voltage segmented bias string."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_bias_shunt import amp,test


def evaluate(job):
    return test(job,slopes=(80,15))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args=parser.parse_args()
    cases=[
        ('low_25W',.9,8.26,8,6.8),('nom_idle',1.,0,8,6.8),('high_idle',1.1,0,8,6.8),
        ('high_hot_idle',1.1,0,8,6.94+.0045*60),
        ('high_single_short',1.1,0,7,6.8),('high_cold_short',1.1,0,7,6.66-.0045*25),
        ('high_short_overload',1.1,200,7,6.66-.0045*25),
        ('high_1V',1.1,1000,8,6.8)]
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[(((args.sic,args.diode),xml,case,line,drive,0,128),args.bav,'light',count,v)
              for case,line,drive,count,v in cases]
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(evaluate,jobs))
    (amp.AMP/'simulation/segmented-bias-shunt.json').write_text(json.dumps(dict(checkpoint='CB-228',
           part='Nexperia BZX58550-B6V8',assumed_slopes_ohm=[80,15],rows=rows,hardware_validated=False),indent=1)+'\n')
