"""Screen primary contact make current including a hypothetical saturating transformer core."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import math
import re

import numpy as np
from check_ht_precharge import AMP,simulate
from check_five_volt_heater_feed import add_heater_feed
from check_main_winding_supply import WARM_HEATER_A
from check_screen_start_clamp import SHA,read_model


def primary_metrics(t,current,hz):
    step=t[1]-t[0]
    width=round(1/(hz*step))
    integral=np.r_[0,np.cumsum(current**2)]
    return dict(peak_A=float(max(abs(current))),
                max_cycle_Arms=float(np.sqrt(max((integral[width:]-integral[:-width])/width))),
                first_100ms_i2t_A2s=float(np.trapezoid(current[t<=.1]**2,t[t<=.1])))


def run(job, step=20e-6):
    nominal,phase,remanence,knee_factor,saturated_fraction,weld,model=job
    turns=nominal/120
    flux_scale=120*math.sqrt(2)/(2*math.pi*50)*turns
    rem=remanence*flux_scale
    knee=knee_factor*flux_scale
    unsat=8*turns**2
    slope=(1/saturated_fraction-1)/unsat
    def adapt(deck):
        assert deck.count('Rheater heater 0 1G')==1
        deck=deck.replace('Rheater heater 0 1G',f'Rheater heater 0 {6.3/WARM_HEATER_A}')
        deck,_=add_heater_feed(deck.rstrip()+'\n',nominal,False,1,bank_F=.010,cap_factor=1.2,
                               series_ohm=.68,turns_factor=1.02,dcr_factor=.8)
        assert 'Rfil fwire fac ' in deck
        deck=deck.replace('(time-.1)/.1','(time-.225)/.1')
        deck=deck.replace(f'Rheater heater 0 {6.3/(3+.15+.0315)}',
                          f'Rheater heater 0 {6.3/(3+.15+.0315)*.10}')
        # Use the manufacturer's -20% DCR corner, then correct to 0 C.
        deck,n=re.subn(r'^(Rprimary line core )([.\deE+-]+)$',
                       lambda m:m[1]+str(float(m[2])*.8*(1-.00393*20)+.10),
                       deck,flags=re.M)
        assert n==1
        # Offset the flux linkage to represent selectable remanence at zero
        # initial exciting current. This is a sensitivity curve, not a core fit.
        mag=f"""Cflux phi 0 1 IC={rem}
Rflux phi 0 1T
Bflux 0 phi I=V(core)
Bmag core 0 I=(V(phi)-({rem}))/{unsat}+{slope}*(max(V(phi)-{knee},0)+min(V(phi)+{knee},0))
"""
        return deck.replace('.end',mag+'.end')
    result=simulate((nominal,phase,680.,3.,'closed' if weld else 'open'),end=.120,
                    guard_model=model,contact_ohm=.5,supply_change=adapt,primary_probe=primary_metrics,sample_step_s=step)
    return dict(nominal_V=nominal,phase_deg=phase,remanence_fraction=remanence,knee=knee_factor,
                saturated_L_fraction=saturated_fraction,ht_bypass_weld=weld,**result['primary'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model=read_model(parser.parse_args().model)
    jobs=[(*x,model) for x in product((120,220),(0,90,180,270),(-.75,0,.75),
                                       (1.05,1.25),(.002,.02),(False,True))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(run,jobs))
    refinements=[]
    for nominal in (120,220):
        worst=max((r for r in rows if r['nominal_V']==nominal),key=lambda r:r['peak_A'])
        job=tuple(worst[k] for k in ('nominal_V','phase_deg','remanence_fraction','knee','saturated_L_fraction','ht_bypass_weld'))+(model,)
        fine=run(job,5e-6)
        assert abs(fine['peak_A']/worst['peak_A']-1)<.01
        refinements.append(fine)
    (AMP/'simulation/primary-make.json').write_text(json.dumps(dict(checkpoint='CB-290',
        model_sha256=SHA,rows=rows,refined_5us=refinements,hardware_verified=False,core_fit=False,
        primary_R_added_ohm=.10,unsaturated_L_at_120_H=8,cold_heater_R_fraction=.10,
        scope='High line, initially empty banks, first 120 ms. Only T1 is downstream of the two automatic contactors. Other supply inrush remains at the manual switch.'),indent=1)+'\n')
