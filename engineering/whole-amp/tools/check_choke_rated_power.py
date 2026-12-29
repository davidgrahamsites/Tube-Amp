"""Match the low-line choke trials at 25 W and retry the truncated high-line case."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_rectifier_choke import amp, test


def match(job):
    models,xml,bav,original=job
    prev=original['simulation']
    mains=prev['mains_V']
    part=original['part']
    points=[(prev['pickup_mVpk'],prev['final']['fundamental_W'])]
    slope=2.6
    rows=[]
    for attempt in range(4):
        x,y=min(points,key=lambda xy:abs(xy[1]-25))
        drive=x+(25-y)/slope
        if drive>22 or drive<6:
            break
        base=(models,xml,f'{part}_{mains}_match_{attempt+1}',.9,drive,0,128)
        r=test((base,bav,mains,part,1.))
        rows.append(r)
        if 'simulation' not in r:
            break
        watts=r['simulation']['final']['fundamental_W']
        if abs(watts-25)<.025:
            break
        slope=(watts-y)/(drive-x)
        if slope<=.05:
            break
        points.append((drive,watts))
    return dict(part=part,mains_V=mains,target_W=25,rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ('sic','diode','bav'):
        parser.add_argument(n)
    args=parser.parse_args()
    orig=json.loads((amp.AMP/'simulation/rectifier-choke.json').read_text())['rows']
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        models=(args.sic,args.diode)
        jobs=[(models,xml,args.bav,r) for r in orig if r.get('simulation',{}).get('line_fraction')==.9]
        with ProcessPoolExecutor(max_workers=5) as pool:
            retry=pool.submit(test,((models,xml,'159ZC_high_1V_fine',1.1,1000.,0,192),args.bav,220,'159ZC',.85))
            matches=list(pool.map(match,jobs))
            high=retry.result()
    (amp.AMP/'simulation/choke-rated-power.json').write_text(json.dumps(dict(checkpoint='CB-258',
        matches=matches,high_line_retry=high,hardware_verified=False),indent=1)+'\n')
