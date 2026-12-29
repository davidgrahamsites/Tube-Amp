"""Match the combined amplifier and heater supply at 25 W on both low mains settings."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_combined_amp_heaters import amp, trial


def match(job):
    models,xml,bav,mains=job
    saved=json.loads((amp.AMP/'simulation/combined-amp-heaters.json').read_text())['rows']
    key='low_US_same_input' if mains==120 else 'low_220_same_input'
    first=next(r for r in saved if r['case']==key)['simulation']
    points=[(first['pickup_mVpk'],first['final']['fundamental_W'])]
    # The initial local slope estimate only chooses a stimulus. Verify it by
    # a direct solve; use the two closest evaluated points for later updates.
    slope=3.15
    rows=[]
    for attempt in range(3):
        x,watts=min(points,key=lambda r:abs(r[1]-25))
        drive=x+(25-watts)/slope
        case=f'{mains}V_low_match_{attempt+1}'
        base=(models,xml,case,.9,drive,0,128)
        row=trial((base,bav,mains,4.8))
        rows.append(row)
        if 'simulation' not in row:break
        actual=row['simulation']['final']['fundamental_W']
        if abs(actual-25)<=.025:break
        slope=(actual-watts)/(drive-x)
        if not .1<slope<15:break
        points.append((drive,actual))
    return dict(nominal_V=mains,baseline_case=key,rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for model in ('sic','diode','bav'):parser.add_argument(model)
    args=parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        with ProcessPoolExecutor(max_workers=2) as pool:
            groups=list(pool.map(match,[((args.sic,args.diode),xml,args.bav,m) for m in (120,220)]))
    output=amp.AMP/'simulation/combined-rated-power.json'
    output.write_text(json.dumps(dict(checkpoint='CB-246',target_W=25,tolerance_W=.025,
                                      groups=groups,hardware_verified=False),indent=1)+'\n')
