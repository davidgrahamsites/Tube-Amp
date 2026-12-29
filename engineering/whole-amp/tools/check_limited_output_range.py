"""Compare matched low-line output and intermediate overloads on 120/220 V mains."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_cathode_current_limit import amp, simulate


def sweep(job):
    models, xml, bav, nominal, drive = job

    def point(line, pickup):
        inputs = (models,xml,f'{nominal}V_{pickup:.5f}mV',line,pickup,0,128)
        return simulate((inputs,bav,1.5,.125,True),nominal_mains=nominal)

    if drive is not None:
        return {'nominal_V':nominal,'kind':'overload','rows':[point(1.1,drive)]}
    trials = []
    for pickup in (8.0,9.0):
        trials.append(point(.9,pickup))
    for _ in range(4):
        if any('simulation' not in row for row in trials):
            break
        def pair(row):
            s = row['simulation']
            return s['pickup_mVpk'], s['final']['fundamental_W']
        points = list(map(pair,trials))
        if min(abs(w-25) for _,w in points) <= .025:
            break
        lower = [p for p in points if p[1] < 25]
        upper = [p for p in points if p[1] > 25]
        if not lower or not upper:
            break
        lo, wl = max(lower,key=lambda p:p[1])
        hi, wh = min(upper,key=lambda p:p[1])
        trials.append(point(.9,lo+(hi-lo)*(25-wl)/(wh-wl)))
    return {'nominal_V':nominal,'kind':'rated','rows':trials}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for model in ('sic','diode','bav'):
        parser.add_argument(model)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [((args.sic,args.diode),xml,args.bav,nominal,drive)
                for nominal in (120,220) for drive in (None,50,100,350,600)]
        with ProcessPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(sweep,jobs))
    dest = amp.AMP / 'simulation/limited-output-range.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-233',rated_target_W=25,
                                    target_tolerance_W=.025,groups=results,hardware_verified=False),indent=1)+'\n')
