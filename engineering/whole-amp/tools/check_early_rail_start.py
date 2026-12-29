"""Trace startup at the early preamp supply on both 372JX primary connections."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json

import numpy as np

from check_charge_winding_permit import TIMES
from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import read_model
import spice_runtime as sp

SIM = AMP/'simulation'
END = 6.
CHARGED_FAULT_S = 3.25


def change_supply(net, mode, corner):
    # Use the established split heater reference and R35 feed. Leave tube
    # current out so the early rail can charge at the light-load extreme.
    old = 'R35 screen pre 10k'
    assert net.splitlines().count(old)==1
    parts = [f'R35 screen feed {680*(1+.05*corner)}']
    if mode=='through_at_start':
        parts.append('Rfailed feed pre .05')
    else:
        ceiling = 285.424 if mode=='high_setpoint' else 267.11
        # A one-quadrant voltage ceiling. The ideal pass stage cannot actively
        # discharge the rail. Source current returns through the transformer.
        # Round the transfer knee over 20 mV. A passive diode supplies the
        # one-way action without a discontinuous behavioral transconductance.
        x=f'(V(feed)-{ceiling}-3)'
        parts.extend([f'Bpass feed driven V=3+.5*({x}+sqrt({x}*{x}+.0004))',
                      'Dpass driven pre delivery', '.model delivery D(Is=1n N=.06 Rs=.2)'])
        if mode=='through_after_charge':
            parts.extend([f'Vfail fault 0 PWL(0 0 {CHARGED_FAULT_S} 0 {CHARGED_FAULT_S+0.00001} 1)',
                          'Sfailed feed pre fault 0 pass_short',
                          '.model pass_short SW(Ron=.05 Roff=1T Vt=.5 Vh=.01)'])
    # R7 and the two actual DC bleeds seen by a shorted C6. C905 separates
    # the first op-amp input at DC; the three attenuator resistors remain.
    parts.extend(['Rplate early raw_clean 100k','Rbleed_clean raw_clean 0 10meg',
                  'Rclean_atten raw_clean 0 10.0105meg'])
    substitutions = {old:'\n'.join(parts), 'R17 pre early 10k':f'R17 pre early {10000*(1+.01*corner)}',
        'R506 screen href 220k':'R506 pre href 39k\nCupref pre href 100n',
        'C505 href 0 47u':'C505 href 0 100n'}
    for source, replacement in substitutions.items():
        assert net.splitlines().count(source)==1,source
        net=net.replace(source+'\n',replacement+'\n')
    return net


def first_above(time, values, level):
    indices = np.flatnonzero(values>=level)
    return float(time[indices[0]]) if indices.size else None


def measure(t, raw, pre, early, href):
    return dict(raw_screen_peak_V=float(max(raw)),pre_peak_V=float(max(pre)),
                early_peak_V=float(max(early)),href_peak_V=float(max(href)),
                early_end_V=float(early[-1]),end_change_over_100ms_V=float(early[-1]-np.interp(t[-1]-.1,t,early)),
                pre_300V_s=first_above(t,pre,300.),early_400V_s=first_above(t,early,400.),
                early_450V_s=first_above(t,early,450.),
                samples=[dict(time_s=when,raw_V=float(np.interp(when,t,raw)),pre_V=float(np.interp(when,t,pre)),
                              early_V=float(np.interp(when,t,early))) for when in (.1,.5,1.5,3.,3.25,3.35,4.,6.)])


def run(case, model, *, step=100e-6, cut_s=None):
    mode, nominal, scale, phase, corner = case
    job=(nominal,phase,680*(1+.01*corner),TIMES[1]+.006,'timed')
    stage=(TIMES[0]+.006,180*(1+.01*corner))
    row=simulate(job,end=END,bank_factor=1+corner*.20,film_factor=1+corner*.10,guard_model=model,
                 line_scale=scale,contact_ohm=.5,stages=[stage],cut_s=cut_s,sample_step_s=step,
                 supply_change=partial(change_supply,mode=mode,corner=corner),preamp_probe=measure)
    return dict(mode=mode,selector_V=nominal,actual_mains_V=scale*nominal,line_scale=scale,phase_deg=phase,
                corner=corner,step_s=step,primary_cut_s=cut_s,preamp=row['preamp'],
                peak_main_V=row['main_max_V'],peak_winding_1cycle_A=row['max_1cycle_A'])


def solve(case, model, *, step=100e-6, cut_s=None):
    incomplete=[]
    for trial_step in (step,step/2,step/4):
        try:
            result=run(case,model,step=trial_step,cut_s=cut_s)
            result['earlier_incomplete']=incomplete
            return result
        except AssertionError as exc:
            sp.cmd('destroy all')
            incomplete.append(dict(step_s=trial_step,reason=str(exc)))
    raise RuntimeError((case,incomplete))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('us1m')
    model=read_model(parser.parse_args().us1m)
    cases=list(product(('setpoint','through_at_start','through_after_charge'),(120,220),(.9,1.,1.1),(0,),(-1,1)))
    cases.extend(product(('high_setpoint','through_at_start'),(120,220),(1.1,),(90,),(-1,1)))
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(partial(solve,model=model),cases))
        worst=max(rows,key=lambda row:row['preamp']['early_peak_V'])
        original=(worst['mode'],worst['selector_V'],worst['line_scale'],worst['phase_deg'],worst['corner'])
        refined=solve(original,model,step=worst['step_s']/2)
        # Make the direct comparison with a first crossing and a deliberately
        # optimistic 20 ms physical interruption of the primary. Stored charge remains.
        cut=[]
        for mode,nominal in product(('through_at_start','through_after_charge'),(120,220)):
            index=cases.index((mode,nominal,1.1,0,-1))
            crossing=rows[index]['preamp']['pre_300V_s']
            assert crossing is not None
            cut.append(solve(cases[index],model,cut_s=crossing+.020))
    assert abs(worst['preamp']['early_peak_V']-refined['preamp']['early_peak_V'])<.2
    assert max(r['preamp']['pre_peak_V'] for r in rows if r['mode']=='setpoint')<267.12
    record=dict(checkpoint='CB-333',hardware_verified=False,forecast_duration_s=END,
                rows=rows,refined_worst=refined,primary_cut_trials=cut,
                outline='Current 372JX staged rectifier at 120 V/60 Hz and 220 V/50 Hz; 0.1 and 0.05 ms maximum steps. '
                        'Unloaded tube branches, split 39k/39k heater reference, raw clean-output bleeds with C6 short. '
                        'The normally regulated curves use one-way port bounds. A failed-through port tests loss of '
                        'regulation without credit for either pass gate. The 20 ms primary interruption is an imposed trial. '
                        'A light-load start and a subsequent charged fault do not establish the transistor startup, heat or SOA.')
    (SIM/'early-rail-start.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
