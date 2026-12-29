"""Screen the output-stage bias and resistance tradeoff in the coupled JX model."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from check_coupled_main_supply import AMP, BOARD, child, loop

BASE_TRIM=16577.1484375
CASES = {
    'low_quiet': (1,.9,7.8),
    'low_driven': (1,.9,12.85),
    'high_idle': (0,1.1,0),
    'high_overdrive': (2,1.1,200),
}
POINTS = [(4700,BASE_TRIM),(4700,8000),(4700,25000),(3300,BASE_TRIM),
          (2200,BASE_TRIM),(3300,8000),(2200,8000),(1000,BASE_TRIM)]


def run(args, xml, screen, trim, name):
    index,line,drive=CASES[name]
    job=[args.sic,args.diode,str(xml),index,220,line,True,False,.6,72,
               drive,'372JX',trim,screen]
    try:
        row=child(job)
    except RuntimeError as error:
        first_failure=str(error).split('ValueError:')[-1].strip()
        job[8:10]=[.8,384]
        job.append(True)
        try:
            row=child(job)
        except RuntimeError as retry:
            return dict(case=name,screen_ohm=screen,trim_ohm=trim,
                        first_failure=first_failure,solver_failure=str(retry).split('ValueError:')[-1].strip())
        return dict(case=name,screen_ohm=screen,trim_ohm=trim,
                    first_failure=first_failure,simulation=row)
    return dict(case=name,screen_ohm=screen,trim_ohm=trim,simulation=row)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    args=parser.parse_args()
    output=AMP/'simulation/output-operating-points.json'
    with TemporaryDirectory() as directory:
        xml=Path(directory)/'main.xml'
        subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
        jobs=[(screen,trim,name) for screen,trim in POINTS for name in CASES]
        with ThreadPoolExecutor(max_workers=5) as pool:
            rows=list(pool.map(lambda job:run(args,xml,*job),jobs))
    output.write_text(
        json.dumps(dict(checkpoint='CB-203',rows=rows),indent=1)+'\n')
