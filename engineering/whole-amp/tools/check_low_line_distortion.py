"""Locate the low-line rising 5% distortion crossing with the coupled JX reference."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_coupled_main_supply import AMP, BOARD, child, loop


def measure_crossing(args, xml, mains, rated):
    trials=[]
    def test(drive):
        row=child([args.sic,args.diode,str(xml),1,mains,.9,True,False,2.4,128,drive,'372JX'])
        trials.append(row)
        return row['final']['thd_pct']
    high = rated['pickup_mVpk']
    high_thd = rated['final']['thd_pct']
    low = high * .50
    low_thd = test(low)
    if not low_thd < 5 < high_thd:
        raise ValueError(('5% crossing requires a wider bracket',mains,low_thd,high_thd))
    for _ in range(9):
        fraction = max(.10,min(.90,(5-low_thd)/(high_thd-low_thd)))
        drive = low + fraction*(high-low)
        thd = test(drive)
        if abs(thd-5)<=.015:
            return trials
        if thd<5:
            low,low_thd=drive,thd
        else:
            high,high_thd=drive,thd
    raise RuntimeError(('5% crossing failed to converge',mains))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    args=parser.parse_args()
    matched=json.loads((AMP/'simulation/winding-line-output.json').read_text())
    low_line=[trials[-1] for trials in matched['trials'] if trials[-1]['line_fraction']==.9]
    with TemporaryDirectory() as directory:
        xml=Path(directory)/'main.xml'
        subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
        with ThreadPoolExecutor(max_workers=2) as workers:
            trials=list(workers.map(lambda row:measure_crossing(args,xml,row['mains_V'],row),low_line))
    (AMP/'simulation/winding-low-line-distortion.json').write_text(json.dumps(
        dict(checkpoint='CB-202',target_thd_pct=5,trials=trials),indent=1)+'\n')
