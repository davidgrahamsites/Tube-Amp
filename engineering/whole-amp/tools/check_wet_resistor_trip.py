"""Replay the revised reverb resistor at both lifetime limits in the loaded amplifier."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from check_reverb_trip_shunt import SIM, amp, export, native_parts, native_wet, read_model, run


def replay(entry, models, xml, diode):
    resistance, case = entry
    result = run(case, models, xml, diode, bounce=True, series_ohms=resistance)
    result['R616_ohm'] = resistance
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic', 'us1g', 'bav', 'us1m'):
        parser.add_argument(name)
    args = parser.parse_args()
    limits = json.loads((SIM/'wet-resistor-part.json').read_text())['resistance_bounds_ohm']
    detectors = json.loads((SIM/'filtered-return-trip.json').read_text())['detectors']
    jobs = []
    for row in detectors:
        for fault in ('receiver_held', 'series_held'):
            phases = (0, 90, 180, 270) if row['params']['tone_Hz']==1000 and row['filter_corner']<0 else (0,)
            for phase in phases:
                # Reuse the two interrupted closures. The last 50 us transition
                # finishes at the full 25 ms trip allocation, including driver delay.
                case = (row['params'], row['filter_corner'], row['late_trip_s'], fault, phase,
                        .025-.00005, 1., 1e-5)
                jobs.extend((resistance, case) for resistance in limits)
    with TemporaryDirectory() as tmp, ProcessPoolExecutor(max_workers=4) as pool:
        path = Path(tmp)
        xml = path/'main.xml'
        export(amp.BOARD, xml)
        native_parts(xml)
        native_wet(path)
        solve = partial(replay, models=(args.sic,args.us1g,args.bav), xml=str(xml), diode=read_model(args.us1m))
        rows = list(pool.map(solve, jobs))
        assert all('trace' in row for row in rows), 'A loaded replay truncated'
        worst = max(range(len(rows)), key=lambda index: rows[index]['trace']['max_100ms_cathode_A'])
        resistance, case = jobs[worst]
        refined = solve((resistance, (*case[:-1], 5e-6)))
    assert 'trace' in refined
    report = dict(checkpoint='CB-332', hardware_verified=False, final_contact_time_s=.025,
                  limit_100ms_cathode_A=.150, rows=rows, refined=refined,
                  scope='Original detector events, six tubes, failed mixer mute, shorted tube limiter, one failed dry contact. '
                        'Forced 16 V peak at OUT_BUF, two interruptions before the K3 contact settles. '
                        'R616 is the only passive value changed in this model. Temperature and relay travel are prototype checks.')
    (SIM/'wet-resistor-trip.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
