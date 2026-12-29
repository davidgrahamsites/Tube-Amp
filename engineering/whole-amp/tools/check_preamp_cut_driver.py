"""Check the preamp sense divider, isolated gate driver and series power switch."""
from itertools import product
import json

from check_preamp_local_cut import DELAY, FEED_MIN, RAW_LIMIT, SIM, TRIP, bounds


def main():
    local=json.loads((SIM/'preamp-local-cut.json').read_text())
    assert local['trip_used_V']==TRIP and local['independent_off_time_allocation_s']==DELAY
    # Four equal top resistors repeat one error sign for the two extreme ratios.
    # The 10 mV term covers input offset, hysteresis and wiring allowance.
    rows=[]
    for eh,el,ev,offset,leak in product((-.0035,.0035),(-.0035,.0035),(-.002,.002),
                                         (-.010,.010),(-100e-9,100e-9)):
        hi,lo=4*294e3*(1+eh),10.2e3*(1+el)
        gain=1+hi/lo
        trip=(2.5*(1+ev)+offset)*gain+leak*hi
        # Add 20 mV actual overdrive and 1 mV tracking allowance at the input pin.
        rows.append(dict(rising_V=trip,ready_V=trip+.021*gain,gain=gain))
    first=min(row['rising_V'] for row in rows)
    last=max(row['rising_V'] for row in rows)
    ready=max(row['ready_V'] for row in rows)
    min_gain=min(row['gain'] for row in rows)
    tau=(1/(1/1.176e6+1/10200))*1.0035*25e-12
    slew_lag=tau*RAW_LIMIT/(FEED_MIN*45e-6)/min_gain
    assert first>285.424 and ready<TRIP and slew_lag<.001
    # Verify the earlier HD bank can be retained. RF+RS carry the main
    # current. Bias feeds in parallel get no credit for any downstream drop.
    hd=(SIM.parents[1]/'component-selection/heater-divider-rating/results/monitor-startup-550.cir').read_text()
    for element in ('RF IN D 100','RS S REGIN 646','RB1 IN RBMID 74850.0','RB2 RBMID GREF 74850.0',
                    'RB21 IN RB2MID 74850.0','RB22 RB2MID GREF2 74850.0','CIN CIN OUT 1e-07'):
        assert hd.splitlines().count(element)==1
    resistance=1/(1/(.95*100+646)+2/(.95*149700))
    assert resistance>FEED_MIN
    trapped_charge=120e-9*40+2*20e-9  # local regulator capacitor and gate-charge allocation
    covered_peak=bounds(45e-6,DELAY)['peak_bound_V']+trapped_charge/45e-6
    assert covered_peak<300
    # Shorted regulator at a discharged output bounds switching stress more
    # severely than the normally triggered opening at approximately 297 V.
    current=RAW_LIMIT/FEED_MIN
    transition_W=RAW_LIMIT**2/(4*FEED_MIN)
    max_rds_trial=12.5
    result=dict(checkpoint='CB-338',hardware_verified=False,driver='TPSI3050DWZR',switch='STF2N95K5',
        regulator='TPS7A1633DGNR',sense_comparator='TLV3201',independent_reference='REF3425',
        threshold_cases=len(rows),allocated_rising_V=[first,last],full_overdrive_by_V=ready,
        earliest_trip_margin_over_healthy_V=first-285.424,input_time_constant_s=tau,
        ramp_tracking_lag_V=slew_lag,allocated_input_cap_F=25e-12,delay_allocation_s=DELAY,
        divider_total_fraction=.0035,reference_total_fraction=.002,
        detector_test_overdrive_V=.020,comparator_delay_max_s_at_20mV=55e-9,
        driver_command_off_max_s_at_datasheet_load=3e-6,driver_loss_of_power_typ_s=100e-6,
        timing_trial_s=dict(logic_and_wiring=5e-6,driver=3e-6,loaded_gate=10e-6,comparator=55e-9),
        minimum_feed_equivalent_ohm=resistance,local_charge_trial_C=trapped_charge,
        extra_charge_step_V=trapped_charge/45e-6,bounded_pre_peak_V=covered_peak,
        serial_switch_voltage_rating_V=950.,serial_switch_max_leak_A_at_125C=50e-6,
        voltage_margin_at_550V_excluding_overshoot=950.-RAW_LIMIT,
        absolute_max_empty_start_A=current,peak_linear_transition_W=transition_W,
        energy_limit_for_2us_transition_J=transition_W*2e-6,
        rds_max_25C_10V_ohm=5.,hot_rds_sensitivity_ohm=max_rds_trial,
        on_W_at_25mA=max_rds_trial*.025**2,upper_full_bank_charge_J_in_switch=
            .5*165e-6*RAW_LIMIT**2*max_rds_trial/(FEED_MIN+max_rds_trial),
        charge_typ_nC=10.,charge_trial_nC=20.,secondary_cap_min_at_bias_F=47e-9,
        secondary_cap_needed_for_trial_F=20*20e-9/10.,power_transfer_setting_ohm=7320,
        MOS_gate_series_ohm=47.,gate_pull_down_ohm=220000.,driver_3V3_typ_A=.0031,
        allocated_added_24V_A=.008,min_regulator_input_hold_s=4.7e-6*(23.08-.8-5)/.008,
        sources=['https://www.ti.com/lit/ds/symlink/tpsi3050.pdf','https://www.st.com/resource/en/datasheet/stf2n95k5.pdf',
                 'https://www.ti.com/lit/ds/symlink/tlv3201.pdf','https://www.ti.com/lit/ds/symlink/ref3425.pdf',
                 'https://www.ti.com/lit/ds/symlink/tps7a16.pdf'],
        scope='Independent sense, powered three-wire disable. The comparator delay requires overdrive. '
              'The TI driver limit is specified at 3.3 V, steady secondary rails and its test load. '
              'System timing, exact divider drift, startup readiness, hot SOA, carrier parasitics, '
              'loss-of-power response and auxiliary current still need verification.')
    assert sum(result['timing_trial_s'].values())<DELAY
    (SIM/'preamp-cut-driver.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
