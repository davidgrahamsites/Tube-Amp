"""Test two independent charge signals against early commands, a failed step and missing pulses."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
import numpy as np

from check_charge_winding_permit import SIM, CURRENT_LIMIT_A, GAIN, OFFSET_A
from check_ht_precharge import simulate
from check_screen_start_clamp import SHA, read_model
from check_start_detector_window import indicated_peak, WINDOWS

STEP_PATH = 1/(1/680.+1/180.5)
ALIVE_A = .030


def sample(times,t,shunt,heater,voltage,bank,hz):
    marks=[]
    for when in times:
        use=(t>=when-1/hz)&(t<when)
        current=-shunt[use]/.1
        phases=[current[heater[use]>=0],current[heater[use]<0]]
        marks.append(dict(peak_A=float(max(current)),small_half_A=float(min(max(p) for p in phases)),
                          peak_V=float(max(abs(voltage[use])))))
    return marks


def decide(mark,stage,gain, *, current_gain=GAIN, current_offset=OFFSET_A):
    vl,vh=indicated_peak(mark['peak_V'],gain)
    i=mark['peak_A']
    il,ih=max(0.,i*(1-current_gain)-current_offset),i*(1+current_gain)+current_offset
    pulse=mark['small_half_A']
    pulse_low,pulse_high=pulse*(1-current_gain)-current_offset,pulse*(1+current_gain)+current_offset
    low,high=WINDOWS[stage]
    resistance=(680.,STEP_PATH)[stage]
    # Permit only in the overlap between measured voltage and 80–120% of Ipeak*R.
    return dict(always=(vl>=1.05*low and vh<=.95*high and ih<.95*CURRENT_LIMIT_A[stage]
                        and pulse_low>1.05*ALIVE_A and vl>=.80*ih*resistance and vh<=1.20*il*resistance),
                possible=(vh>=.95*low and vl<=1.05*high and il<1.05*CURRENT_LIMIT_A[stage]
                          and pulse_high>.95*ALIVE_A and vh>=.80*il*resistance and vl<=1.20*ih*resistance))


def replay(job):
    name,mode,load,nominal,phase,model=job
    times={'early_first':(.10,3.),'early_final':(1.5,1.53)}.get(mode,(1.5,3.))
    start=3. if load else 0.
    restart=dict(lost_s=2.,restore_s=start,load_ohm=load) if load else None
    step=(times[0]+.006,180.)
    stages=[] if mode=='step_open' else [step]
    def change(net):
        for key,old in [('rect_a_open','D3 hv_a da hvrect'),('rect_b_open','D5 hv_b db hvrect')]:
            if mode==key:
                assert net.count(old)==1
                return net.replace(old,'Rfault '+' '.join(old.split()[1:3])+' 1G')
        return net
    run=simulate((nominal,phase,680.,times[1]+.006,'timed'),end=start+times[1]+.1,
                 restart=restart,stages=stages,bank_factor=1.2,film_factor=1.1,guard_model=model,
                 contact_ohm=.5,charge_probe=partial(sample,times),supply_change=change)
    marks=run['independent_charge']
    return dict(profile=name,mode=mode,nominal_V=nominal,phase_deg=phase,times_s=times,marks=marks,
                healthy_sensor=[decide(m,i,1.) for i,m in enumerate(marks)],
                half_sensor=[decide(m,i,.5) for i,m in enumerate(marks)])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    normal=[]
    for row in json.loads((SIM/'charge-winding-permit.json').read_text())['rows']:
        marks=[dict(peak_A=m['peak_A'],small_half_A=min(m['positive_half_A'],m['negative_half_A']),
                    peak_V=m['path_peak_V']) for m in row['commands']]
        normal.append(dict(profile=row['profile'],healthy_sensor=[decide(m,i,1.) for i,m in enumerate(marks)],
                           half_sensor=[decide(m,i,.5) for i,m in enumerate(marks)]))
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    jobs=[(name,mode,load,m,p,model) for name,load in {'cold_unloaded':None,**loads}.items()
          for mode,m,p in product(('early_first','early_final','step_open','rect_a_open','rect_b_open'),
                                   (120,220),(0,90))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(replay,jobs))
    (SIM/'charge-agreement.json').write_text(json.dumps(dict(checkpoint='CB-275',model_sha256=SHA,
        ratio=[.8,1.2],min_each_half_A=ALIVE_A,reference_runs=normal,challenge=results,
        hardware_verified=False),indent=1)+'\n')
