"""Replay the dry PA and wet buffer voltage steps together across the actual mixer."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from math import pi
import json

import numpy as np

from check_filtered_return_trip import COILS
from check_mixer_fault_paths import SIM
import spice_runtime as sp

EDGE = 100e-6
RISE = 1e-6


def waveform(initial, final, at, rise):
    return f'PWL(0 {initial:g} {at:.12g} {initial:g} {at+rise:.12g} {final:g})'


def run(case, *, step=.25e-6, end=.003, wet_offset=0., periodic=None):
    rail, sign, wet_mode, coupler, relay, corner, grid = case
    low,high=(0.,rail) if sign>0 else (rail,0.)
    wet_before,wet_after={'quiet':(0.,0.),'single_step':(0.,-20.*sign),
                          'opposed_reversal':(20.*sign,-20.*sign)}[wet_mode]
    def drive(initial, final, at):
        if periodic is None:
            return waveform(initial,final,at,RISE)
        hz,duty,_ = periodic
        width=duty/hz-RISE
        assert width>0 and (1-duty)/hz>RISE
        return f'PULSE({initial:g} {final:g} {at:.12g} {RISE} {RISE} {width:.12g} {1/hz:.12g})'
    if coupler=='intact':
        barrier=f'Cout pa_after port {1.1e-6*(1+.1*corner)}'
    elif coupler=='one_short':
        barrier=f'Cout pa_after port {2.2e-6*(1+.1*corner)}'
    else:
        assert coupler=='both_short'
        barrier='Rfailed pa_after port .05'
    # For the limiting R618 voltage case, lower the dry feed resistance
    # while raising R618 and the mixer bleed. Also trial the reverse corner.
    r618=1e6*(1+.032*corner)
    rwet=(482.557,645.283)[corner>0]
    clamp_knee=(23.,40.)[corner>0]
    harness=(30e-12,500e-12)[corner>0]
    net=f'''Current Reverb mixer fault
Vamp pa 0 {drive(low,high,EDGE)}
Rbank pa pa_after {2724*(1-.02*corner)}
{barrier}
Rport port 0 1meg
Rmonitor port offset 1meg
Voffset offset 0 2.5
Rseries port filter_in 30
C926 filter_in 0 {470e-12*(1+.01*corner)}
C927 filter_mid 0 {82e-12*(1+.01*corner)}
C928 dry 0 {120e-12*(1+.05*corner)}
C929 dry 0 {680e-12*(1+.01*corner)+harness}
C601 dry send 100n
R601 send send_in 1.37meg
R602 send_in 0 100k
R612 dry mix {100e3*(1-.032*corner)}
R24 mix 0 {10e6*(1+.032*corner)}
R618 wet mix {r618}
R617 wet 0 {1e6*(1+.032*corner)}
Vwet outbuf 0 {drive(wet_before,wet_after,EDGE+wet_offset)}
R616 outbuf outac {rwet}
C607 outac wet {1e-6*(1+.1*corner)}
Rk3 wet 0 {1 if relay=='closed' else 1e12}
* Piecewise anti-series Zener bound, plus independent pair capacitance.
Bclamp wet 0 I=(max(0,V(wet)-{clamp_knee})-max(0,-V(wet)-{clamp_knee}))/220
Cz wet 0 {1e-9 if corner>0 else 5e-12}
'''
    for (ref,_,inductance,dcr,srf),(node,tail) in zip(COILS,(('filter_in','filter_mid'),('filter_mid','dry'))):
        cap=(1+.2*corner)/(inductance*(2*pi*srf)**2)
        net+=f'R{ref} {node} lead_{ref} {dcr*(1+.00393*60)}\n'
        net+=f'L{ref} lead_{ref} {tail} {inductance*(1+.1*corner)}\nC{ref} {node} {tail} {cap}\n'
    if grid!='disconnected':
        grid_pf={'light_grid':5.,'connected':80.}[grid]
        net+=f'C19 mix pi_grid 22n\nR25 pi_grid tail 1meg\nVtail tail 0 60\nCgrid pi_grid 0 {grid_pf}p\n'
    else:
        assert grid=='disconnected'
    sp.load(net+'.options method=gear maxord=2 reltol=1e-5\n.end')
    names=('v(wet)','v(mix)','v(dry)','v(pa)','v(outbuf)')
    sp.cmd('save '+' '.join(names))
    sp.cmd(f'tran {step} {end} 0 {step}')
    t=np.asarray(sp.vector('time'))
    assert t.size and t[-1]>=end-1e-12,sp.logs[-5:]
    wet,mix,dry,pa,buffer=(np.asarray(sp.vector(k)) for k in names)
    difference=mix-wet
    peak=int(np.argmax(abs(difference)))
    power=difference**2/r618
    result=dict(rail_V=rail,direction=sign,wet_mode=wet_mode,coupler=coupler,K3=relay,
                corner=corner,phase_inverter_grid=grid,R618_ohm=r618,step_s=step,end_s=end,
                wet_offset_s=wet_offset,R618_peak_V=float(abs(difference[peak])),
                signed_R618_V_at_peak=float(difference[peak]),R618_peak_time_s=float(t[peak]),
                dry_V_at_peak=float(dry[peak]),wet_V_at_peak=float(wet[peak]),mix_V_at_peak=float(mix[peak]),
                R618_peak_W=float(max(power)),R618_energy_J=float(np.trapezoid(power,t)),
                initial_R618_V=float(difference[0]),final_R618_V=float(difference[-1]))
    if periodic is not None:
        hz,duty,cycles=periodic
        cycle_rms=[]
        for index in range(cycles):
            lo,hi=EDGE+index/hz,EDGE+(index+1)/hz
            assert hi<=t[-1]+1e-13
            inside=(t>lo)&(t<hi)
            times=np.r_[lo,t[inside],hi]
            volts=np.r_[np.interp(lo,t,difference),difference[inside],np.interp(hi,t,difference)]
            cycle_rms.append(float(np.sqrt(np.trapezoid(volts**2,times)*hz)))
        result.update(frequency_Hz=hz,duty=duty,cycles=cycles,cycle_RMS_V=cycle_rms,
                      maximum_cycle_RMS_V=max(cycle_rms),maximum_cycle_mean_W=max(cycle_rms)**2/r618)
    sp.cmd('destroy all')
    return result


def main():
    native=json.loads((SIM/'mixer-fault-paths.json').read_text())['native']['reverb_copper']
    assert native['R601']['value']=='1.37M' and native['R612']['value']=='100k'
    guard_path=SIM.parent/'effects-loop/common-buffer/results/guarded-cutoff.json'
    guard=json.loads(guard_path.read_text())
    guarded=max(row['peak_V_guard_opens'] for row in guard['pass_short_running'] if 'peak_V_guard_opens' in row)
    separate=[row['case'] for row in guard['pass_short_running'] if 'peak_V_guard_opens' not in row]
    jobs=list(product((guarded,350.),(-1,1),('quiet','single_step','opposed_reversal'),
                      ('intact','one_short','both_short'),('open','closed'),(-1,1),
                      ('light_grid','connected','disconnected')))
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(run,jobs))
    idx=max(range(len(rows)),key=lambda i:rows[i]['R618_peak_V'])
    # Full AC barrier and both barriers shorted are distinct initial conditions.
    # Replay the worst in each class near the edge, then run it far into decay.
    limits=[]
    for coupler in ('intact','one_short','both_short'):
        n=max((i for i,c in enumerate(jobs) if c[3]==coupler),key=lambda i:rows[i]['R618_peak_V'])
        case=jobs[n]
        phase=[run(case,step=.125e-6,wet_offset=offset) for offset in (-20e-6,-5e-6,0.,5e-6,20e-6)]
        peak=max(phase,key=lambda row:row['R618_peak_V'])
        fine=run(case,step=.0625e-6,wet_offset=peak['wet_offset_s'])
        assert abs(peak['R618_peak_V']-fine['R618_peak_V'])<.1
        limits.append(dict(coupler=coupler,phase=phase,refined=fine,
                           long_tail=run(case,step=10e-6,end=.25,wet_offset=peak['wet_offset_s'])))
    report=dict(checkpoint='CB-335',hardware_verified=False,source_rise_s=RISE,guarded_PA_peak_V=guarded,
                CB010_cases_without_guard_open_peak=separate,rows=rows,worst_coarse=rows[idx],timing_and_refinements=limits,
                scope='Held-through U903 with the two dry shunts open. PA jumps across its complete single supply in 1 us. '
                      'Imposed wet-buffer steps follow settled initial conditions; the opposite 40 V step includes a '
                      'polarity change between +20 V and -20 V. Native 1.37M send and a separately tested C19/grid port. '
                      'Zener piecewise slopes, cable capacitance and the winding model require prototype checks. '
                      'Worst simultaneous combinations are stress trials, not predicted single-fault occurrence rates.')
    (SIM/'mixer-capacitor-fault.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
