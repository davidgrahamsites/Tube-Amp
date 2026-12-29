"""Reapply mains before both warm bypass contacts have finished opening."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import re
import numpy as np

from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import read_model, SHA

SIM = AMP/'simulation'
LOSS = 1.0
RELEASE = {'held':(None,None), 'final_first':(.020,.012), 'step_first':(.012,.020)}


def replay(job, *, cut_after_return=None, winding_trip_A=None,
           release_delays=None, line_scale=1.1, heater_probe=None):
    nominal,phase,gap,profile,loads,order,model=job
    step,final=RELEASE[order] if release_delays is None else release_delays

    def command(seconds):
        if seconds is None:
            return '1'
        at=LOSS+seconds
        return f'PWL(0 1 {at} 1 {at+.0001} 0)'

    def change(deck):
        # Both contacts were energized during playing before the outage.
        deck,n=re.subn(r'^Vallow command 0 .*$', 'Vallow command 0 '+command(final),deck,flags=re.M)
        assert n==1
        extra=(f'Vstep_on step_on 0 {command(step)}\n'
               'Sstep charge step_out step_on 0 bypass_model\nRstep step_out main 180\n')
        return deck.replace('.end',extra+'.end')

    def marks(t,shunt,heater,path,bank,hz):
        first=t<=1/hz
        held=np.ones(len(t),dtype=bool) if final is None else t<final-gap
        # A closed 0.5 ohm final contact sees the complete resistor-path voltage.
        current=abs(path[held])/.5
        return dict(bank_at_return_V=float(bank[0]), first_cycle_shunt_peak_A=float(max(-shunt[first]/.1)),
                    final_contact_return_peak_A=float(max(current)) if current.size else None)

    d=simulate((nominal,phase,680,1.5,'open'),end=LOSS+gap+.10,guard_model=model,
               restart=dict(lost_s=LOSS,restore_s=LOSS+gap,load_ohm=loads),
               bank_factor=1.2,film_factor=1.1,contact_ohm=.5,line_scale=line_scale, heater_probe=heater_probe,
               supply_change=change,charge_probe=marks, winding_trip_A=winding_trip_A,
               cut_s=LOSS+gap+cut_after_return if cut_after_return is not None else None)
    row = dict(mains_V=nominal,phase_deg=phase,gap_s=gap,profile=profile,order=order,
                winding_one_cycle_A=d['max_1cycle_A'],first_trip_s=d['first_fast_trip_s'],
                **d['independent_charge'])
    if heater_probe is not None:
        row['heater_detection'] = d['heater_detection']
    if winding_trip_A is not None:
        row.update(late_trip_s=d['winding_trip_s'], bank_final_V=d['main_final_V'])
    return row


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    jobs=[(m,p,g,name,r,order,model) for (name,r),m,p,g,order in
          product(loads.items(),(120,220),(0,90),(.001,.010,.020,.050),RELEASE)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(replay,jobs))
    assert len(rows)==96
    result=dict(checkpoint='CB-282', release_after_loss_s=RELEASE, line_scale=1.1,
                early_trip_Arms=.4275, model_sha256=SHA, rows=rows,
                scope='Precharged warm high line. Primary interruption is not commanded in these comparisons.',
                hardware_verified=False)
    (SIM/'bypass-short-outage.json').write_text(json.dumps(result,indent=1)+'\n')
