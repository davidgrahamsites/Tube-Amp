"""Control failures and the independent opening path. No credit for a successful mute command."""
from itertools import product
import numpy as np
import logic
import cutoff


def raw_end(values,pF,fall_us=50.):
    # MUTE released at constant 15.75 V. No direct rail capacitance or clamps.
    # Drive the supply to zero with a linear ramp. Let the pin source 5 uA throughout.
    cases=[]
    for a,b,p in logic.corners('mute',values):
        dt=fall_us*1e-6
        mat=np.array([[1/a+1/b,-1/b],[-1/b,1/b+1/p]])
        r=np.diag(np.sqrt([1/logic.CW,1e12/pF]))
        a1=r@mat@r
        rate=np.linalg.solve(mat,[1/a,0.])
        idle=np.linalg.solve(mat,[0.,5e-6])
        vals,vec=np.linalg.eigh(a1)
        z=r@vec@np.diag((1.-np.exp(-vals*dt))/vals)@vec.T@np.linalg.solve(r,rate)
        final=idle+logic.RAIL/dt*z
        cases.append(float(final[1]))
    return max(cases)


def timing():
    rails=cutoff.result()
    u3=rails['VP']['fall_V'][0]
    high=logic.static('mute',logic.TRIAL,logic.MIN)['need_V']
    deadline=logic.release('mute',logic.TRIAL)['time_us']
    start=rails['bridge']['start_V']
    records=[]
    for current,cap in product((.003,.1,1.,3.),(80.,120.,160.,200.)):
        # Use a fixed-supply crossing time only as an optimistic comparison.
        # A moving rail gives no warranty of that crossing.
        demand=current+.0005
        at_gate=start-demand*100./cap
        at_open=start-demand*300./cap
        records.append(dict(load_A=current,cap_uF=cap,after_100us_V=at_gate,
           after_300us_V=at_open,over_10V=at_open>=10,over_4V5=at_open>=4.5,
           from_13V1_us=(logic.MIN-high)*cap/demand,from_trip_us=(u3-high)*cap/demand))
    path=rails['amplifier']['worst']
    delay=300.
    return dict(needed_V=high,detector_min_fall_V=u3,after_overdrive_step_V=start,
        fixed_supply_settle_us=deadline,rail_at_50us_no_isolation_V=0.,
        switch_deadline_us=delay,VA_remaining_at_300us_V=path['start_V']-.005*delay/240,
        VA_at_Q2_1ms_V=path['start_V']-.005*1000/240,
        gate_available_at_5V5_V=rails['amplifier']['shunt_gate_min_V_at_5V5'],
        reserve_to_5V5_ms=1000*path['time_to_5V5_s'],logic_independent=True,
        current_for_10V_at_120uF_A=rails['bridge']['max_load_for_10V_A'],cases=records)


def result():
    return dict(timing=timing(),open_mute_no_clamp_V={name:{str(pf):raw_end(v,pf)for pf in (50,100,150)}
        for name,v in [('F',logic.F),('lower_current',logic.LIGHT),('clamped_values_only',logic.TRIAL)]})
