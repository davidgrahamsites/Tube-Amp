"""Compare separately sensed center-tap charging current with both voltage decisions."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json

import numpy as np

from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import read_model, SHA
from check_start_detector_window import indicated_peak, WINDOWS

SIM = AMP/'simulation'
TIMES = (1.5, 3.)
# Allow gain error, shunt tolerance and an input-referred offset on the new path.
GAIN = .03
OFFSET_A = .003
CURRENT_LIMIT_A = (.155, .300)


def measure(t, shunt_v, heater, voltage, bank, hz):
    marks = []
    for when in TIMES:
        window = (t >= when-1/hz) & (t < when)
        ct = -shunt_v[window]/.1
        marks.append(dict(peak_A=float(np.max(ct)),min_A=float(np.min(ct)),
                          positive_half_A=float(np.max(ct[heater[window]>0])),
                          negative_half_A=float(np.max(ct[heater[window]<0])),
                          path_peak_V=float(max(abs(voltage[window]))),bank_min_V=float(min(bank[window]))))
    return marks


def replay(job):
    name,load,nominal,scale,phase,corner,model=job
    start=3. if load else 0.
    restart=dict(lost_s=2.,restore_s=start,load_ohm=load) if load else None
    case=(nominal,phase,680.*(1+corner*.01),3.006,'timed')
    settings=dict(end=start+3.35,bank_factor=1+corner*.2,film_factor=1+corner*.1,
                  restart=restart,guard_model=model,contact_ohm=.5,line_scale=scale)
    step=(1.506,180.*(1+corner*.01))
    run=simulate(case,**settings,stages=[step],charge_probe=measure)
    rows=run['independent_charge']
    for i,row in enumerate(rows):
        current=row['peak_A']
        row['ct_min_A']=current*(1-GAIN)-OFFSET_A
        row['ct_max_A']=current*(1+GAIN)+OFFSET_A
        row['current_permits_all']=row['ct_max_A']<CURRENT_LIMIT_A[i]*.95
        row['current_can_permit']=row['ct_min_A']<=CURRENT_LIMIT_A[i]*1.05
        low,high=indicated_peak(row['path_peak_V'],.5)
        floor,ceiling=WINDOWS[i]
        row['half_voltage_can_permit']=high>=floor*.95 and low<=ceiling*1.05
    blocked=next((i for i,r in enumerate(rows) if not r['current_can_permit']),None)
    result=dict(profile=name,nominal_V=nominal,line_scale=scale,phase_deg=phase,corner=corner,
                commands=rows,current_block_step=blocked)
    if blocked is not None:
        # Keep the shunt in-circuit for the guarded replay as well.
        guarded=simulate((*case[:-1],'open'),**settings,stages=[step] if blocked==1 else [],
                         cut_s=start+TIMES[blocked]+.020,charge_probe=measure)
        result.update(guarded_winding_Arms=guarded['max_1cycle_A'],guarded_main_final_V=guarded['main_final_V'])
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    jobs=[(name,load,m,s,p,c,model) for name,load in {'cold_unloaded':None,**loads}.items()
          for m,s,p,c in product((120,220),(.9,1.1),(0,90),(-1,1))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(replay,jobs))
    (SIM/'charge-winding-permit.json').write_text(json.dumps(dict(checkpoint='CB-274',model_sha256=SHA,
        shunt_ohm=.1,gain_allowance=GAIN,offset_allowance_A=OFFSET_A,trip_A=CURRENT_LIMIT_A,
        threshold_tolerance=.05,rows=rows,hardware_verified=False),indent=1)+'\n')
