"""Close the feedback loop on the winding and cathode trips with the revised EL34 divider."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_loaded_trip_response import SIM, amp, limits, read_model, run


TOP = 16500.
SLOW = .268


def latest_detection(trace, same_divider):
    # A healthy trace wholly below the new minimum cannot assert the comparator.
    # Otherwise use crossings replayed with the actual divider under test.
    if same_divider:
        tube = [r['late_s'] for r in trace['analog_tube']]
    else:
        assert max(r['peak_A'] for r in trace['analog_tube']) < limits(TOP)[0]
        tube = [None]
    detections = []
    for phase in trace['sensed']:
        limit = next(r for r in phase['limits'] if r['factor']==1.05 and r['slow_nominal_A']==SLOW)
        for analog in tube:
            events = [v for v in (limit['fast_s'],limit['slow_s'],analog) if v is not None]
            if not events:
                return None
            detections.append(min(events))
    return max(detections)


def variants(case, selector):
    # Replay one missing actuator at a time for the heavy tube fault and healthy overload.
    if (case,selector) in (('sustain',120),('short_1k',220)):
        return ((False,False),(True,False),(False,True))
    return ((False,False),)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    args=parser.parse_args()
    baseline=json.loads((SIM/'loaded-trip-response.json').read_text())
    new_open=[]
    decisions=[]
    with TemporaryDirectory() as temp, ProcessPoolExecutor(max_workers=4) as workers:
        xml=str(Path(temp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        solve=partial(run,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m),tube_divider=TOP)
        controls=[]
        closed=[]
        def actuate(params,trace,same_divider):
            at=latest_detection(trace,same_divider)
            decisions.append(dict(case=params['name'],selector_V=params['selector_V'],latest_detection_s=at))
            if at is not None:
                for mute_lost,primary_lost in variants(params['name'],params['selector_V']):
                    closed.append(workers.submit(solve,params,trip=at,disable_mute=mute_lost,disable_primary=primary_lost))
        for row in baseline['rows']:
            params=row['params']
            if params['short_B'] or params['name']=='healthy_low_E':
                if params['name']=='healthy_low_E':
                    params=dict(params,end_s=2.)
                controls.append(workers.submit(solve,params))
        for row in baseline['rows']:
            params=row['params']
            if not params['short_B'] and params['name']!='healthy_low_E':
                actuate(params,row['trace'],False)
        for work in controls:
            row=work.result()
            new_open.append(row)
            if 'trace' in row:
                actuate(row['params'],row['trace'],True)
        results=[work.result() for work in closed]
    (SIM/'loaded-trip-actions.json').write_text(json.dumps(dict(checkpoint='CB-311',hardware_verified=False,
        open_loop_source='loaded-trip-response.json',upper_divider_ohm=TOP,lower_divider_ohm=1000,
        equivalent_tube_threshold_A=limits(TOP),slow_nominal_A=SLOW,new_open_loop=new_open,decisions=decisions,
        actuated=results),indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
