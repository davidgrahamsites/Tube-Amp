"""Check low-line alternatives at equal power and look for high-line stress."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

from check_output_operating_points import AMP, BOARD, BASE_TRIM, child, loop


def compare(args, xml, screen, trim):
    def run(index, line, drive, end, steps):
        return child([args.sic,args.diode,str(xml),index,220,line,True,False,
                      end,steps,drive,'372JX',trim,screen,True])
    result=dict(screen_ohm=screen,trim_ohm=trim,trials=[])
    x0,x1=7.,10.
    p0=run(1,.9,x0,.8,96)
    p1=run(1,.9,x1,.8,96)
    result['trials'].extend([p0,p1])
    for _ in range(7):
        watts0=p0['final']['fundamental_W']
        watts1=p1['final']['fundamental_W']
        if (x1-x0)*(watts1-watts0)<=0:
            raise ValueError(('Nonmonotonic drive',screen, trim,x0,x1))
        x2=x1+(25-watts1)*(x1-x0)/(watts1-watts0)
        if not 0<x2<18:
            raise ValueError(('Outside comparison range', x2))
        sample=run(1,.9,x2,2.4,128)
        result['trials'].append(sample)
        if abs(sample['final']['fundamental_W']-25)<.025:
            break
        x0,p0,x1,p1=x1,p1,x2,sample
    else:
        raise RuntimeError('Could not match 25 W')
    result['idle']=run(0,1.1,0,2.4,128)
    result['driven']=run(1,1.1,18,1.6,128)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    args=parser.parse_args()
    candidates=[(4700,25000),(3300,BASE_TRIM),(2200,BASE_TRIM),
                (2200,25000),(1000,BASE_TRIM)]
    with TemporaryDirectory() as directory:
        xml=Path(directory)/'main.xml'
        subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
        with ThreadPoolExecutor(max_workers=5) as pool:
            rows=list(pool.map(lambda pair:compare(args,xml,*pair),candidates))
    (AMP/'simulation/operating-point-matched.json').write_text(
        json.dumps(dict(checkpoint='CB-203',rows=rows),indent=1)+'\n')
