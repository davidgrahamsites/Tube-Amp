"""Check the 372JX reference with the coupled six-tube load near 25 W."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_coupled_main_supply import AMP, BOARD, child, loop


def sweep(args, xml, mains, line=1, hot=False):
    trials=[]
    def run(index, drive, duration, steps):
        job=[args.sic,args.diode,str(xml),index,mains,line,hot,False,duration,steps,drive,'372JX']
        row=child(job)
        trials.append(row)
        return row['final']['fundamental_W']
    run(0,0,2.4,128)
    x0,x1=(7.,9.) if line>=1 else (9.,13.)
    p0=run(1,x0,.75,96)
    p1=run(1,x1,.75,96)
    for _ in range(6):
        if (p1-p0)*(x1-x0) <= 0:
            raise ValueError(('Unexpected response slope', x0,x1,p0,p1))
        x2=x1+(25-p1)*(x1-x0)/(p1-p0)
        if not 0 < x2 < 18:
            raise ValueError(('Outside clean-channel test range', x2))
        p2=run(1,x2,2.4,128)
        if abs(p2-25)<=.015:
            return trials
        # Keep the farthest previous point for a well-conditioned local slope.
        if abs(x2-x0)<abs(x2-x1):
            x0,p0=x1,p1
        x1,p1=x2,p2
    raise RuntimeError('25 W search failed to converge')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    parser.add_argument('--line-corners',action='store_true')
    args=parser.parse_args()
    with TemporaryDirectory() as directory:
        xml=Path(directory)/'main.xml'
        subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
        if args.line_corners:
            from itertools import product
            corners = list(product((120,220),(.9,1.1)))
            with ThreadPoolExecutor(max_workers=4) as workers:
                results=list(workers.map(lambda case:sweep(args,xml,*case,hot=True),corners))
            (AMP/'simulation/winding-line-output.json').write_text(json.dumps(
                dict(checkpoint='CB-202',winding='372JX',copper_C=80,trials=results),indent=1)+'\n')
            raise SystemExit(0)
        with ThreadPoolExecutor(max_workers=2) as workers:
            results=list(workers.map(lambda mains:sweep(args,xml,mains),(120,220)))
    (AMP/'simulation/winding-rated-output.json').write_text(json.dumps(
        dict(checkpoint='CB-201',winding='372JX',same_bias_trim_as_372FX=True,trials=results),indent=1)+'\n')
