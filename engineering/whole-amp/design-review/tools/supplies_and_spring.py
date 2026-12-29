"""Recheck stored energy, restart, reset, winding and spring assumptions separately."""
from hashlib import sha256
from math import pi,sqrt
import json
from native_checks import WHOLE,OUT

SIM=WHOLE/'simulation'
FILES=[*(SIM/(name+'.json') for name in ['parallel-reservoir-start','preamp-start-pass',
        'preamp-start-stress','heater-array-start','reverb-flyback','reverb-driver-margin']),
        WHOLE/'control-switching/results/u3-reset-window.json',
        WHOLE.parent/'component-selection/current-build/power-rail-filter-parts.json',
        WHOLE/'expression-control/results/panel-wet-calibration.json',WHOLE/'mechanical/fit-register.json']


def storage(cold,heater,parts):
    rows=cold['rows']
    assert len(rows)==64 and all(r['permitted'] for r in rows)
    peak=max(r['bank_peak_V'] for r in rows+[f['result'] for f in cold['refined']])
    capacitance=cold['nominal_parallel_uF']*1e-6
    diag=parts['R17']['CB348_diagnostic']
    drop=diag['B_EARLY_initial_V']-diag['B_PRE_initial_V']
    r17_W=drop**2/diag['R17_ohm']
    assert abs(r17_W-diag['initial_peak_W'])<1e-8
    threshold=parts['capacitor_bank']['C26_screen_choke_trial_CB261']
    return dict(cases=len(rows),mains_V=sorted(set(r['mains_V'] for r in rows)),
        peak_V=peak,nominal_capacitance_F=capacitance,
        nominal_energy_at_peak_J=.5*capacitance*peak**2,tau_440k_nominal_s=440000*capacitance,
        nominal_half_bleed_W_at_peak=(peak/2)**2/220000,
        ideal_high_C_current_fraction=1.2/(1.2+.8),
        cold_scope=cold['scope'],heater_trial=[dict(V=r['mains_V'],checks=r['CB499']) for r in heater['runs']],
        R17_fault_peak_W=r17_W,R40_fault=parts['R40']['CB435'],
        C26_different_choke_fault=threshold,capacitor_layout=parts['capacitor_bank']['panasonic']['current_layout'],
        note='Use the largest saved voltage with nominal C as an illustration. No upper bound on fault energy, sharing or discharge time. The two bleed resistors are in series across the parallel bank. Verify residual voltage independently.')


def protection(runs,stress,resets):
    delayed=[r for r in runs['runs'] if r['pass']['max_lm317_diff_V']>40]
    assert [r['name'] for r in delayed]==['132 V delay 1 ms','132 V delay 10 ms','132 V delay 50 ms']
    static=resets['divider']['profile_results']
    low=min(x['falling_min_V'] for x in static.values())
    high=max(x['rising_max_V'] for x in static.values())
    limits=resets['requirements']
    fixed=next(p for p in resets['fixed_candidates'] if p['part']=='TPS3808G50DBVR')
    return dict(reference_tests=len(runs['runs']),LM317L_N_limit_V=40,
                both_delayed=[dict(case=r['name'],first_over_limit_us=1e6*r['pass']['first_lm317_over_40V_after_request_s'],
                model_peak_after_limit_V=r['pass']['max_lm317_diff_V']) for r in delayed],
                stress_test_first_violation_us={r['name']:r['pass']['first_rating_violation_s']*1e6
                    for r in stress['runs'] if r['pass']['first_rating_violation_s'] is not None},
                model_limit='Do not treat voltages after crossing 40 V as device predictions. These imposed common delays are challenge tests.',
                fixed_worst_release_V=fixed['worst_release_max_V'],
                fixed_shortfall_V=fixed['worst_release_max_V']-limits['minimum_healthy_rail_V'],
                profiles=len(static),adjustable_fall_min_V=low,adjustable_release_max_V=high,
                after_noise_fall_mV=1000*(low-limits['minimum_falling_trip_V']),
                after_noise_rise_mV=1000*(limits['maximum_rising_release_V']-high),
                timing=resets['timing']['existing_220nF_timing_screen'],
                bench_pending=resets['timing']['assertion_limit'])


def spring(fit,mix,fly,driver):
    tank=fit['tank_received']
    basis=tank['design_basis']
    assert basis['impedance_test_frequency_Hz'] is None and basis['maximum_drive_current_mA'] is None
    winding={}
    for port in ('input','output'):
        r=basis[port+'_DC_resistance_ohm']
        z=basis[port+'_impedance_ohm']
        x=sqrt(z*z-r*r)
        winding[port]=dict(owner_DCR_ohm=r,supplier_Z_ohm=z,illustrative_L_mH=x/(2*pi),
                           magnitude_check_ohm=sqrt(x*x+r*r))
    control=mix['panel_zero_pedal_toe_fallback']
    assert {row['inserted']:row['wet_command'] for row in control}=={True:1.,False:0.}
    return dict(tank_label=tank['exact_label']['model_marking'],winding=winding,
        assumptions='Simple series RL only if supplier magnitudes apply at 1 kHz. No verified drive limit, shell path, acoustic transfer or impulse response.',
        physical_shell_verified=tank['photo_observations']['electrical_bonding_verified'],
        nominal_feedback_ohm=mix['trim']['nominal_required_ohm'],command_cases=control,
        mute=dict(flyback_cases=len(fly['rows']),largest_resistor_peak_W=fly['largest_one_resistor_peak_W'],
             magnetic_energy_mJ=1000*fly['largest_initial_magnetic_J'],NPN_candidate=driver['candidate'],
             pinout=driver['pinout'],device_rating_V=driver['collector_rating_V'],driver_limit=driver['limits']))


def main():
    cold,pre,stress,heater,fly,driver,reset,parts,mix,fit=[json.loads(p.read_text()) for p in FILES]
    out=dict(source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in FILES},
             hardware_test_performed=False,bank=storage(cold,heater,parts),protection=protection(pre,stress,reset),
             spring=spring(fit,mix,fly,driver))
    print({key:out['bank'][key] for key in ['mains_V','peak_V','nominal_energy_at_peak_J','tau_440k_nominal_s']})
    print(out['protection']['both_delayed'],out['protection']['after_noise_rise_mV'])
    print(out['spring']['winding'])
    (OUT/'systems.json').write_text(json.dumps(out,indent=2,allow_nan=False,ensure_ascii=False)+'\n')


if __name__=='__main__':
    main()
