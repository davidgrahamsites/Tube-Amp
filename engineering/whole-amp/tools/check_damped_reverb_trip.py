"""Replay measured-in-model K3 timing in the coupled amp, including contact bounce sensitivity."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from check_reverb_trip_shunt import SIM, amp, export, native_parts, native_wet, read_model, run


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('sic','us1g','bav','us1m'):
        parser.add_argument(arg)
    args=parser.parse_args()
    coils=json.loads((SIM/'reverb-flyback.json').read_text())
    path_times={path:max(row['trip_to_settled_trial_s'] for row in coils['rows'] if row['path']==path)
                for path in ('both_paths','one_R_short','one_path_open','TVS_open')}
    prior=json.loads((SIM/'filtered-return-trip.json').read_text())
    jobs=[]
    for row in prior['detectors']:
        p=row['params']; c=row['filter_corner']
        for state in ('receiver_held','series_held'):
            for path,when in path_times.items():
                phases=(0,90,180,270) if p['tone_Hz']==1000 and c<0 and path=='one_R_short' else (0,)
                if p['tone_Hz']!=1000 and path!='one_R_short':
                    continue
                for phase in phases:
                    # The 50 us transition ends at the computed settled time.
                    jobs.append((path,(p,c,row['late_trip_s'],state,phase,when-50e-6,1.,1e-5)))
    with TemporaryDirectory() as temp,ProcessPoolExecutor(max_workers=4) as pool:
        path=Path(temp);xml=path/'main.xml'
        export(amp.BOARD,xml);native_parts(xml);native_wet(path)
        solve=partial(run,models=(args.sic,args.us1g,args.bav),xml=str(xml),diode=read_model(args.us1m),bounce=True)
        results=list(pool.map(solve,[args for _,args in jobs]))
        for (source,_),row in zip(jobs,results,strict=True):
            row['flyback_state']=source
        resolved=[(i,row) for i,row in enumerate(results) if 'trace' in row]
        assert resolved
        i,worst=max(resolved,key=lambda pair:pair[1]['trace']['max_100ms_cathode_A'])
        refined=solve((*jobs[i][1][:-1],5e-6))
        refined['flyback_state']=jobs[i][0]
    record=dict(checkpoint='CB-330',hardware_verified=False,
        scope='Six-tube model, 16 V stiff wet source, classic mixer mute failed, one shorted tube limiter, individual dry-contact failures. K3 has two interrupted first closures, ending its final transition at each CB-329 time. Delays are parameter trials, not guaranteed relay measurements.',
        path_delay_s=path_times,rows=results,refined=refined)
    (SIM/'damped-reverb-trip.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
