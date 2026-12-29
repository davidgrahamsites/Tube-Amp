"""Compute the loose two-shunt fixture limits from the retained return-mute checks."""
import csv
import hashlib
import json
from math import exp, log
from pathlib import Path

AUX = Path(__file__).resolve().parents[1]
WHOLE = AUX.parent
OUT = AUX / 'results/return-mute-bench-interface.json'
WORKSHEET = AUX / 'results/return-mute-measurement-template.csv'


def read(path):
    return json.loads(path.read_text())


def hold_case(cap_uF, added_load_ohm, crossing, floor, current, preload):
    resistance = preload if added_load_ohm is None else 1 / (1/preload + 1/added_load_ohm)
    cap = cap_uF * 1e-6
    interval = resistance * cap * log((crossing + current*resistance) / (floor + current*resistance))
    return {'effective_cap_uF': cap_uF, 'extra_parallel_load_ohm': added_load_ohm,
            'time_to_floor_us': interval*1e6, 'time_left_after_100us_command_us': interval*1e6 - 100,
            'crossing_slope_mV_per_us': (current + crossing/resistance)/cap*1e-3,
            'rail_after_100us_V': (crossing + current*resistance)*exp(-100e-6/(resistance*cap)) - current*resistance}


def write_blank_worksheet():
    fields = [
        'capture_id', 'condition', 'affected_island', 'feed_polarity', 'branch',
        'temperature_C', 'source_V', 'series_R_ohm', 'probe_R_Mohm', 'probe_C_pF',
        'branch_V', 'feed_current_mA', 'branch_current_after_probe_mA', 'current_uncertainty_mA',
        'branch_voltage_uncertainty_V', 'held_bridge_reserve_V', 'fault_origin_us',
        'permission_low_us', 'RUN_low_us', 'healthy_clamp_interval_start_us',
        'healthy_clamp_interval_end_us', 'affected_gate_floor_us', 'permission_elapsed_uncertainty_us',
        'closure_to_floor_uncertainty_us', 'late_edge_count', 'latched_to_fresh_ARM',
        'scope_trace_file', 'notes']
    controls = [('forced_PLAY', ''), ('forced_MUTE',''), ('branch_A_open_other_in_MUTE',''),
                ('branch_B_open_other_in_MUTE','')]
    faults = [('enable_wire_open', side) for side in ('A','B')]
    faults += [('gate_charge_lost', side) for side in ('A','B','both')]
    with WORKSHEET.open('w',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        for condition, affected in controls + faults:
            for sign in ('+', '−'):
                for branch in ('A','B'):
                    writer.writerow(dict(condition=condition, affected_island=affected,
                                         feed_polarity=sign, branch=branch))


def run():
    timer_path = AUX / 'results/return-gate-timer-replay.json'
    dual_path = AUX / 'results/return-dual-gate-sense.json'
    timer, dual = read(timer_path), read(dual_path)
    crossing, floor = timer['common_gate_boundary_V'], 15.75
    current, preload = .003, 33000
    loss = [hold_case(c, r, crossing, floor, current, preload)
            for c in (2.2, 4.7) for r in (None, 1000, 100)]
    assert abs(loss[0]['time_to_floor_us'] - dual['min_time_from_common_boundary_to_floor_us']) < 1e-6
    open_cases = [r for r in timer['open_cases'] if r['node']=='clock enable' and r['pF']==250]
    assert [r['edges'] for r in open_cases] == [0, 1, 2, 3]
    assert open_cases[2]['us'] < 100 < open_cases[3]['us']
    # The retained synthesis advances one worst-case timer-width interval per extra accepted edge.
    # Keep the fixed path delay. This is an incompatibility within that timing model.
    widest = timer['width_at_0p2percent_us'][1]
    physical_gap = timer['max_normal_returned_interval_us']
    incompatible = {}
    for fault, first, third in [('open_enable_250pF', open_cases[0]['us'], open_cases[3]['us']),
                               ('clock_only_after_gate_crossing', timer['worst_clock_gated_us'][0],
                                timer['worst_clock_gated_us'][3])]:
        fixed = first - widest
        assert abs(third - (fixed + 4*widest)) < .00001
        required_max = (100 - fixed) / 4
        assert required_max < physical_gap
        incompatible[fault] = {'non_timer_delay_us': fixed, 'largest_pulse_width_for_3_edges_us': required_max,
                               'shortest_allowed_width_must_exceed_us': physical_gap,
                               'best_possible_3_edge_time_even_with_zero_timer_tolerance_us': fixed + 4*physical_gap}
    source_min, source_max, resistor_min, resistor_max = 2.97, 3.03, 990., 1010.
    clamp, off_current = .50, .25e-3
    witness_path = AUX/'results/return-mute-witness.json'
    witness = read(witness_path)
    paths = [witness_path, timer_path, dual_path, AUX/'results/return-series-echo.json',
             WHOLE/'tools/check_return_island_loss.py', WHOLE/'tools/check_return_bridge_detector.py',
             WHOLE/'simulation/return-gate-endpoints.json', WHOLE/'simulation/return-playing-shunts.json',
             WHOLE/'effects-loop/common-buffer/tools/bridge_shunt.py', WHOLE/'effects-loop/common-buffer/tools/dual_bridge.py',
             Path(__file__).resolve()]
    return {
        'title':'When do both effects-return mute switches conduct?', 'hardware_verified':False,
        'scope':'Low-voltage bench check for loss of one floating gate supply and a broken clock-enable conductor. The transformer, high-voltage amp and printed boards are not needed. The tests measure different time intervals.',
        'paths':{
            'gate_voltage':'CB-486 uses two TLV4041R1YKAR sense branches per island. One sends READY through ISO7041F INA pin 3. The second controls SN74AUP1G97DBVR C pin 6. With B pin 1 low, A pin 3 AND C drives Y pin 4 and ISO7041F INB pin 4. The returning clock traverses both islands and two independent LTC6993-2 timers. The CB-486 timing follow-up uses 30.1 kΩ at pin C and 158 kΩ on each timer.',
            'open_enable':'Open the conductor from the second comparator output to C pin 6. Pin C is active high. Its pulldown stays attached to the receiving pin. There is no active-low /OE pin in this gate. Opening a different central or tester /OE wire requires its own circuit and timing origin.',
            'actuator':'The central permission signal clears the RUN latch. The two UCC5350SB drive channels and two IXDI609SI inverters command separate UJ3N065080K3S shunts. Each full branch includes four steering diodes, held bias, current-limiting resistor and its own return. Keep each gate driver and its local return separate. The JFET conducts near zero gate-to-source voltage during mute.',
            'audio_history':'CB-397 allocated 100 ns to each isolating driver and 75 ns to each inverter under its stated load. CB-401/404 imposed a 50 ns local command edge and inspected JR1 starting 100 ns after that command. CB-406 inspected VGS. These times do not measure the actual shutoff chain. CB-412 imposed commands on loss of charging. CB-413/414 established the 15.75 V audio study floor. CB-486 replaced the earlier voltage monitor.'},
        'timing':{'permitted_command_us':100, 'gate_fall_origin_V':crossing, 'gate_floor_V':floor,
            'direct_READY_to_permission_us_from_gate_origin':timer['worst_direct_us'],
            'clock_path_to_permission_us_from_gate_origin_by_0_to_3_extra_edges':timer['worst_clock_gated_us'],
            'open_clock_to_permission_at_total_250pF':open_cases,
            'open_direct_READY_to_permission_at_total_250pF_us':timer['direct_ready_open_250pF_us'],
            'shortest_timer_minus_longest_healthy_return_gap_us':timer['healthy_slack_us'],
            'third_edge_timer_conflict':incompatible,
            'third_edge_decision':'In the retained late-edge model, t = fixed delay + (N + 1) × maximum timer width. Shortening the timer enough to cover three accepted late edges would make it expire during an allowed healthy clock interval. To require this third edge and keep the 100 µs limit, suppress false edges earlier or add an independent fault veto; verify the new path at the physical fault. A faster timer setting alone cannot meet both.',
            'threshold_spread_on_same_ramp_us':dual['spread_between_earliest_and_latest_corner_us'],
            'gate_test':'Mark the first affected island falling through 16.253914 V. Time permission low from that crossing. Separately record RUN low and the first sustained conduction of each physical branch. Both branches must conduct before any affected island reaches 15.75 V. Record remaining time to that crossing. Marking the first, higher detector trip is not equivalent.',
            'open_wire_test':'Hold both gate supplies healthy. Open the selected enable lead. Time central permission low from the physical interruption. Both shunts must follow and remain conducting until fresh ARM. The project assigns 100 µs to permission. It has no separate 100 µs conduction limit for a healthy-rail wire break. For a combined break and supply fault use both time origins and the actual failing rail floor.',
            'uncertainty':'Report the worst elapsed time plus measurement uncertainty for permission and the smallest positive conduction-to-floor margin minus its uncertainty. At 250 pF the two-extra-edge wire break has 1.679 µs of modeled margin. A third accepted rising edge fails. Resolve the open and logic edges better than the margin. Use a common timebase. A calibrated fault-switch command may supply an earlier conservative trigger; a late trace then needs the physical break or a bounded switch delay.'},
        'charge_loss':{'model':'R = 33 kΩ in parallel with any extra drain. I = 3 mA including the receiver and sensing allowance. Time = R C ln[(Vstart + I R)/(Vfloor + I R)]. Only the actual effective capacitance counts.',
            'cases':loss, 'minimum_effective_cap_for_100us_to_floor_with_nominal_load_uF':2.2*100/loss[0]['time_to_floor_us'],
            'independent_warning':'Loss of charging gives 318.12 µs at 2.2 µF. A parallel 1 kΩ fault leaves 56.89 µs and 100 Ω leaves 6.78 µs. The latter is shorter than the modeled direct permission delay. These resistance cases calculate the effect of a faster fall, without asserting a short-circuit current rating. Use a programmed ramp or current-limited load for the bench comparison. A detector operating on a rail that jumps below its floor cannot promise advance warning of that jump. An upstream warning must precede it by the measured end-to-end delay, or a protected local store must supply that time under the specified fault. A capacitance directly across a hard short cannot guarantee a hold interval.'},
        'current_witness':{'fixture':'Isolate the two audio branch inputs from each other on the bench. Keep the actual bridge, current limit, reserve bias, independent return and drive on each. Connect a steady +3.00 V through its own measured 1.00 kΩ resistor to each branch input, referred to that branch’s audio return. Repeat using −3.00 V. Keep the physical isolation between gate supplies. Use isolated or properly rated differential probes across floating nodes. Ordinary ground clips on the floating supplies would join the two islands.',
            'method':'Record both input-to-return voltages on a common timebase. Ifeed = (Vsource − Vbranch)/Rtest at each isolated test input. For settled DC, subtract Vbranch/Rprobe to obtain current into the branch. During a transition include probe displacement current Cprobe × dVbranch/dt in the correction or its uncertainty. The branch also has its own capacitance. Establish the 10 µs plateau with open-path controls and actual fitted wiring before timing either switch.',
            'worksheet':'return-mute-measurement-template.csv',
            'nominal_model':witness['nominal_closure_reference'],
            'calibration':'Measure forced PLAY, forced MUTE, then each branch physically open with its partner held in MUTE. Repeat both signs at the test temperature and reserve voltage. A valid loaded fixture must meet both absolute MUTE guards in forced MUTE after uncertainties. PLAY and its own disconnected-branch control must have |Ibranch| + uncertainty below 0.25 mA, and the other branch must still meet both MUTE guards. If controls overlap or fail, mark the capture inconclusive. Record both branch currents separately on each fault event.',
            'current_interpretation':'Report current in the direction of its test source. A sustained current above its open/PLAY interval but below the healthy-clamp conditions identifies a conducting yet inadequately clamped branch. It cannot earn closure credit. The 2.16 V forward-bias reserve is independent of the falling 16.254 V gate supply. Record actual reserve voltage under forced MUTE and during the fault. The modeled 147 mA circulating reserve current greatly exceeds the roughly 3 mA external stimulus.',
            'source_range_V':[source_min,source_max], 'series_resistor_range_ohm':[resistor_min,resistor_max],
            'maximum_absolute_branch_V_for_conduction':clamp,'minimum_current_implied_mA':1000*(source_min-clamp)/resistor_max,
            'maximum_expected_absolute_current_at_clamp_mA':1000*(source_max+clamp)/resistor_min,
            'play_max_abs_current_mA':1000*off_current,'minimum_play_abs_branch_V':source_min-off_current*resistor_max,
            'threshold':'Use the first 10 µs interval satisfying BOTH: signed corrected branch current minus its uncertainty ≥2.4 mA, and |Vbranch| plus its uncertainty ≤0.50 V. Use the start of that interval as the healthy-clamp marker. At the specified nominal feed and probe the voltage guard implies 2.49995 mA into the branch at its near edge. Confirm the healthy clamp persists until fresh ARM. Record separately any degraded current or depleted forward-bias reserve. These thresholds identify the loose loaded branch; CB-404 used a separate 1.00 V peak limit on the powered, loaded JR1 return from 100 ns after an imposed gate command.'},
        'capture':[
            'Start with forced PLAY and MUTE, then repeat with branch A open and B open separately. Confirm each displayed current identifies only its own complete branch. Measure the response to a shorting link at the same test pads. Retain both input voltages and the actual source values. Verify that probe loading cannot turn an open branch into a pass.',
            'Use the same scope timebase for the fault marker, permission, both branch currents and falling gate supply when applicable. Use digital channels for timer inputs, READY, permission and RUN. Monitor differential VGS at each JFET in a repeated diagnostic run. Do not substitute RUN, VGS, one branch, or a quiet common audio output for two branch observations.',
            'Repeat charging loss at A, B, and both; force each gate detector high in a separate case while its other channel works. Test the slow source dropout and a 15.70 V plateau where a clock can continue. Use the output isolation switch or a test source to force levels without driving one push-pull output against another.',
            'Open active-high enable on A and B separately. Check different clock phases and monitor actual rising edges at the last timer input. Exercise zero to three deliberate extra edges as separate controls, in addition to unforced breaks. Include a direct READY open control. Hold ARM during recovery, then release and give a fresh ARM edge. If A or B fails to conduct, the test fails even if permission meets 100 µs.',
            'Perform the tests at the intended temperature endpoints with measured effective capacitors and pulldowns. Record rail slope, local 2.5 V, clock and timer settings, probe configuration, timing uncertainty, gate A/B and true current A/B. A low-voltage timing witness cannot establish JR1 residual, full-voltage leakage, insulation, or speaker behavior.'
        ],
        'probe_limits':{'floating_enable_total_pF_max':250,'clock_data_total_pF_max':15,'sense_total_leakage_nA_per_branch':25,'fault_enable_leakage_allowance_uA':0.5,'sense_input_10Mohm_probe_nA_at_1p18V':118,'ten_Gohm_probe_nA_at_1p18V':0.118,
            'clock':'Measure total pin, wire, fault switch and probe capacitance. Use a low-capacitance probe for fast nodes. Probe capacitance counts against the 15 pF clock-output budget and the 250 pF open-enable budget. A probe bias current that helps the pulldown can shorten the result.',
            'sense':'Probe the gate supply terminals to define the voltage crossing. A 10 MΩ probe on the 1.18 V comparator input draws 118 nA, above the whole ±25 nA allowance. If a comparator input must be measured, use a buffered high-resistance probe with verified leakage and input capacitance. A 10 MΩ probe across the 16.254 V supply instead adds 1.63 µA to its discharge. Count that load. The 2.2 and 4.7 µF natural falls give 1.588 and 0.743 mV/µs. A voltage error of 1 mV therefore moves the trigger by about 0.63 and 1.35 µs respectively.'},
        'sources':{'TI_logic':'https://www.ti.com/lit/ds/symlink/sn74aup1g97.pdf','TI_isolated_driver':'https://www.ti.com/lit/ds/symlink/ucc5350.pdf','onsemi_JFET':'https://www.onsemi.com/pdf/datasheet/uj3n065080k3s-d.pdf'},
        'source_sha256':{str(p.relative_to(WHOLE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}


if __name__ == '__main__':
    OUT.write_text(json.dumps(run(), indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    write_blank_worksheet()
