"""Bound K3 release with two damped flyback paths and a local drain suppressor."""
import json
from itertools import product

import numpy as np

import spice_runtime as sp
from check_reverb_coil_release import SIM

R = 820.
TOL = .02
LEAK = 50e-6
TRAVEL = .003+.002+.0001
# Effective number of nominal resistors in parallel. A short in one of four
# parts leaves one R in that branch and two R in the other branch.
PATHS={'both_paths':1.,'one_R_short':2/3,'one_path_open':2.,'TVS_open':1.}


def release(row, Rnet, floor, points=2049):
    current=np.geomspace(row['dropout_trial_A'],row['initial_A'],points)
    clamp=Rnet*current if floor is None else np.minimum(Rnet*(current-LEAK),floor-row['rail_V'])
    assert np.min(clamp)>0
    return float(np.trapezoid(row['L_H']/(row['coil_ohm']*current+clamp),current))


def transient(row, effective, step):
    """Compare the slow-bound integral to an independent ngspice current decay."""
    current,Rcoil,L,rail=(row[k] for k in ('initial_A','coil_ohm','L_H','rail_V'))
    floor=14.4
    deck=f'''K3 slow current envelope
Vfeed feed 0 {rail}
Rcoil feed top {Rcoil}
Lfield top drain {L} ic={current}
* Invert the same piecewise drain voltage as two parallel paths:
* the resistor path takes V/R and a bounded leakage source takes 50 uA.
Rreturn drain feed {effective}
Bleak drain feed I={LEAK}*tanh(V(drain,feed)/.001)
Btvs drain 0 I=max(0,V(drain)-{floor})/.01
.options method=gear maxord=2
.end'''
    sp.load(deck);sp.cmd('save i(lfield) v(drain)');sp.cmd(f'tran {step} .05 0 {step} uic')
    t=np.asarray(sp.vector('time'));i=np.asarray(sp.vector('i(lfield)'));v=np.asarray(sp.vector('v(drain)'))
    sp.cmd('destroy all')
    assert t[-1]>=.05-1e-9
    ix=np.flatnonzero(i<=row['dropout_trial_A'])[0]
    return dict(step_s=step,elapsed_s=float(np.interp(row['dropout_trial_A'],i[ix-1:ix+1][::-1],t[ix-1:ix+1][::-1])),
                modeled_drain_peak_V=float(v.max()))


def main():
    baseline=json.loads((SIM/'reverb-coil-release.json').read_text())['timing']
    base=[r for r in baseline if r['clamp_V']==0.]
    rows=[]
    for r,(fault,ratio),floor in product(base,PATHS.items(),(14.4,16.)):
        if fault=='TVS_open' and floor==16.:
            continue
        Rnet=ratio*R*(1-TOL)
        electrical=release(r,Rnet,None if fault=='TVS_open' else floor)
        rows.append(dict(temperature_C=r['temperature_C'],rail_V=r['rail_V'],R23_ohm=r['R23_ohm'],
            L_H=r['L_H'],threshold_factor=r['threshold_factor'],path=fault,
            suppressor_lower_trial_V=None if fault=='TVS_open' else floor,
            effective_return_ohm=Rnet,initial_A=r['initial_A'],electrical_s=electrical,
            trip_to_settled_trial_s=electrical+TRAVEL))
    worst=max(rows,key=lambda r:r['trip_to_settled_trial_s'])
    ref=next(r for r in base if all(r[k]==worst[k] for k in
             ('temperature_C','rail_V','R23_ohm','L_H','threshold_factor')))
    repeats=[transient(ref,worst['effective_return_ohm'],step) for step in (2e-6,.5e-6)]
    assert abs(worst['electrical_s']-repeats[-1]['elapsed_s'])<3e-6
    assert max(x['trip_to_settled_trial_s'] for x in rows)<.025
    peak=max(x['initial_A'] for x in base); Lmax=max(x['L_H'] for x in base)
    loss=peak**2*R*(1+TOL)
    open_tvs_drain=max(x['rail_V'] for x in base)+peak*R*(1+TOL)+1.1
    assert open_tvs_drain+1<30
    volts=26*1.10+1.
    assert volts<30
    record=dict(checkpoint='CB-329',hardware_verified=False,parts=dict(R='4 × Vishay CRCW1210820RFKEA',
            local_drain_TVS='Littelfuse SMBJ16A, cathode to Q2 drain, anode to Q2 source',Q2='AO3400A',
            legs='Two series 820 ohm resistors in each existing diode leg (Reverb D341, Power and Control D342), no parallel plain diode.'),
        rows=rows,worst=worst,time_step_crosscheck=repeats,largest_one_resistor_peak_W=loss,
        largest_initial_magnetic_J=.5*Lmax*peak**2,TVS_open_resistive_drain_V=open_tvs_drain,
        hot_TVS_plus_wiring_trial_V=volts,wiring_spike_allowance_V=1.,
        maximum_wire_energy_J=.5*.0001*peak**2,
        negative_controls={'undamped_flyback_s':max(r['contact_settled_trial_s'] for r in base),
            'Q2_or_drain_TVS_short':'Coil can stay energized while auxiliary +12 V is present.'},
        limits='Makes a slow voltage bound from a 14.4 V clamp floor and 50 uA leakage, plus a separate upper-voltage trial at 1.10 × 26 V. 3 ms travel, 2 ms bounce, 100 us gate delay. These sensitivity and wiring bounds need measurements. Supply remains fixed in this coil decay fixture.')
    (SIM/'reverb-flyback.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
