"""Recompute the existing threshold, permission, charge and added-power allocations."""
import math
import guard_trial as g
import check_preamp_run_permit as permit
def calculate():
    driver=g.CUT
    c=g.CORNERS
    assert len(c)==32 and [c[0]['static'],c[-1]['static']]==driver['allocated_rising_V']
    assert max(d['ready'] for d in c)==driver['full_overdrive_by_V']
    # Compare every original event interval and state transition with CB-340.
    for t in g.RUN['rows']:
        old=permit.replay(t['case'],t['release_s'],t['sense_assertion_trial_s'],t['reference_above_threshold_at_s'])
        assert g.json.loads(g.json.dumps(old))==t
    assert len(g.RUN['rows'])==64
    pre=g.read(g.SIM/'preamp-low-sense.json')
    # Positive increments through a single 45 uF reservoir. No discharge credit.
    C=45e-6
    charge={'feedthrough':550e-9,'local':120e-9*40+2*20e-9,
        'gate':79.2e-9*11+20e-9,'receiver':6.8e-9*11,
        'gate_source':(11/14250+10e-6)*150e-6,'off_leakage':.0001*150e-6}
    assert charge['local']==driver['local_charge_trial_C']
    clean=550-(550-297.4)*math.exp(-150e-6/(646*C))
    legacy=clean+(charge['feedthrough']+charge['local'])/C
    assert abs(legacy-driver['bounded_pre_peak_V'])<1e-9
    ordinary=clean+sum(charge.values())/C
    # Hypothetical one-way transfer of the full current of a stuck source for 150 us.
    extra=11/47*150e-6
    worst=ordinary+extra/C
    allowance=(300-worst)*C
    assert allowance>0
    # Independent sender demand. The original regulator allocation is reserved.
    rmin=4700*.95/6
    rmax=4700*1.05/5
    min_v=g.RUN['raw24_fall_V'][0]
    P=121/rmin
    eff=.70
    period=2.5e-6
    on=1.24e-6
    cap=3.8e-9
    early=9.4*rmin/(rmin+47)
    ka=math.exp(-on/((47*rmin/(47+rmin))*cap))
    kb=math.exp(-(period-on)/(rmin*cap))
    valley=early*(1-ka)*kb/(1-ka*kb)
    early_veto=2./25.2
    late_veto=2.18/22.8
    # DC only after opening. Bound upward charge with 100 uA and no other discharge path.
    rd=1.1862e6*1.0035
    eq={str(load):.0001/(1/load+1/rd) for load in (111000,220320)}
    # Illustrative empty short, no overcurrent interrupt, hot gate at 10.972 V.
    # Level 1 saturation with fixed gate and neglected parallel currents.
    kp=1/(4.2*7)
    a,b=0.,.35
    for _ in range(80):
        i=(a+b)/2
        if .5*kp*max(0,10.972-3-22.8*i)**2>i:a=i
        else:b=i
    dur=C*297.4/b
    loss=.5*(2*(550-(646+22.8)*b)-297.4)*b*dur
    return dict(detector_corners=len(c),thresholds_V=[c[0]['static'],c[-1]['static']],
        overdrive_V=c[-1]['full'],with_tracking_V=c[-1]['ready'],
        max_ramp_lag_V=driver['ramp_tracking_lag_V'],normal_gap_V=c[0]['static']-285.424,
        permit_replays=len(g.RUN['rows']),restart_low_max_V=pre['dynamic_rail_ceiling_V'],
        charge_C=charge,prior_peak_V=legacy,added_peak_V=ordinary,hypothetical_source_C=extra,
        extreme_peak_V=worst,remaining_charge_C=allowance,extra_isolation_F_at550=allowance/550,
        live_source_peak_A=11/47,gate_storage_J=.5*79.2e-9*121,receiver_storage_J=.5*6.8e-9*121,
        weakest_hold_V=valley,one_open_tau_s=rmax*6.8e-9,nominal_gap_s=math.log(2)*2.6e-6,
        max_continuous_bleed_W=P,additional_input_A_at70pct=P/(min_v*eff),
        separate_branch_A=.015,remaining_input_W_at70pct=.015*min_v-P/eff,
        old_remaining_W=24*(driver['allocated_added_24V_A']-driver['driver_3V3_typ_A']),
        current_veto_A=[early_veto,late_veto],
        leakage_eq_V=eq,no_bleed_V=.0001*rd,all_returns_open_s_to_300=(300-297.4)*C/.0001,
        illustrative_uninterrupted_fault=dict(current_A=b,duration_s=dur,switch_J=loss,feed_J=b*b*646*dur))
if __name__=='__main__':print(calculate())
