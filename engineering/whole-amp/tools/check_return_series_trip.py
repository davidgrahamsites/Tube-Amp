"""Release the existing U903 dry series contact on a tube trip, with and without U905."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_receiver_trip_backup import SIM, amp, read_model, test


def replay(job,**kwargs):
    case,delay,shunt=job
    solve=partial(test,series_delay=delay,receiver_works=shunt,**kwargs)
    attempts=[]
    for step in (10e-6,5e-6,2.5e-6):
        result=solve(case,integration_step=step)
        if 'trace' in result:
            break
        attempts.append(dict(integration_step_s=step,incomplete=result['unresolved']))
    result.update(integration_step_s=step,prior_attempts=attempts)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    args=parser.parse_args()
    source=json.loads((SIM/'loaded-trip-actions.json').read_text())['actuated']
    jobs=[]
    for row in source:
        p=row['params']
        if p['name'] not in ('short_1k','short_low_E') or row['disable_mute'] or row['disable_primary']:
            continue
        tests=[(.0012,True,True,phase) for phase in (0,90,180,270)]
        tests.extend(((.005,True,True,0),(.005,False,True,0),(.005,True,False,0)))
        for delay,receiver,primary,phase in tests:
            jobs.append(((p,row['trip_s'],100,.005,16,phase,primary),delay,receiver))
    with TemporaryDirectory() as tmp, ProcessPoolExecutor(max_workers=4) as pool:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        solve=partial(replay,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m))
        rows=list(pool.map(solve,jobs))
    (SIM/'return-series-trip.json').write_text(json.dumps(dict(checkpoint='CB-316',hardware_verified=False,
        contact='U903 AQV256HA, 30 ohm closed; 1 µA off leakage and 150 pF across its output for sensitivity.',
        scope='1 V guitar. Failed EL34 B limiter and failed-open mixer mute. Receiver relay equivalent 100 ohm when healthy. Wet recovery drives 16 V peak from the trip onward. Timings start from the CB-311 late detector event.',
        rows=rows),indent=1,allow_nan=False)+'\n')
