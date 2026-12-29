"""Qualify preamp restart with independent elapsed-sample and complete-cycle counts."""
from hashlib import sha256
import json
from math import ceil, floor, sin, tau
from pathlib import Path


SIM = Path(__file__).resolve().parents[1] / 'simulation'
SAMPLES = 144000
CYCLES = 256
RATE_ERROR = .01


def simulate(selector, hz, rate, scenario, nominal_rate):
    nominal_hz = {120:60, 220:50}[selector]
    shortest = floor(nominal_rate*(1-RATE_ERROR)/(1.05*nominal_hz))-1
    longest = ceil(nominal_rate*(1+RATE_ERROR)/(.95*nominal_hz))+1
    first = previous = None
    periods = 0
    seen_negative = False
    permission = False
    edges = []
    hardware_count = 0
    paired_phase = previous_positive = hardware_ready = joint_ready = False
    joint_edges = []
    cycle_increment = 2 if scenario in ('double_cycle_count','both_counts_double') else 1
    tick_increment = 2 if scenario in ('double_sample_count','both_counts_double') else 1
    for index in range(ceil(12*rate)+1):
        time = index/rate
        # Raw analogue readiness and the between-sample event flag are inputs.
        # The brief-event trial delivers a captured fault at the next conversion.
        latched_event = scenario=='between_sample_veto' and index==ceil(rate*2.801003)
        inhibited = (latched_event or scenario=='monitor_absent'
                     or (scenario=='ready_late' and time<.8)
                     or (scenario=='charge_returns' and 2.8<=time<3.)
                     or (scenario=='fault_after_ready' and 5.65<=time<5.7))
        phase = hz * (2 if scenario=='twice_phase_frequency' else 1)
        sample = .7*sin(tau*phase*time)
        if scenario=='no_negative_half':
            sample = abs(sample)
        # The separate 5 V circuit uses physical +/- heater polarity, not
        # software increments or a replay of the ADC's conversion clock.
        raw = sin(tau*hz*time*(2 if scenario=='hardware_twice_phase' else 1))
        positive = raw > .19 or scenario=='hardware_positive_stuck'
        negative = raw < -.19 and scenario!='hardware_positive_stuck'
        if scenario=='positive_chatter' and .21<raw<.49:
            positive = index%4==0
        if inhibited:
            first = previous = None
            periods = 0
            seen_negative = False
            hardware_count = 0
            paired_phase = hardware_ready = False
        else:
            # 74HC74 stage A sets on a rising positive output. Only the
            # opposite half-cycle clears it. Its falling edge clocks the 4040.
            if negative:
                if paired_phase:
                    hardware_count = (hardware_count+1) % 4096
                    if hardware_count==256:
                        hardware_ready = True
                paired_phase = False
            elif positive and not previous_positive:
                paired_phase = True
            if previous is not None and index-previous>longest:
                first = previous = None
                periods = 0
            if sample <= -.20:
                seen_negative = True
            elif seen_negative and sample >= .20:
                seen_negative = False
                if previous is None or not shortest<=index-previous<=longest:
                    first = index
                    periods = 0
                else:
                    periods += cycle_increment
                previous = index
        ready = (first is not None and periods>=CYCLES
                 and (index-first)*tick_increment>=SAMPLES and not inhibited)
        if ready != permission:
            edges.append(dict(time_s=time, ready=ready, elapsed_intervals=index-first if ready else None,
                              counted_periods=periods))
            permission = ready
        joint = ready and hardware_ready and not inhibited
        if joint != joint_ready:
            joint_edges.append(dict(time_s=time,ready=joint,hardware_count=hardware_count))
            joint_ready = joint
        previous_positive = positive
    return dict(selector_V=selector, heater_Hz=hz, conversion_rate_Hz=rate, scenario=scenario,
                minimum_period_samples=shortest,maximum_period_samples=longest,edges=edges,
                digital_and_hardware_edges=joint_edges)


def main():
    names = ('preamp-restart.json','winding-sensor-margin.json','preamp-run-permit.json')
    charge, adc, latch = [json.loads((SIM/n).read_text()) for n in names]
    rate = adc['output_rate_Hz']
    dwell = charge['dwell_trials'][-1]['time_s']
    assert rate==32000 and dwell==4 and latch['storage']=='SN74LVC1G74DCUR'
    scenarios = ('normal','double_cycle_count','double_sample_count','between_sample_veto',
                 'charge_returns','ready_late','fault_after_ready','no_negative_half',
                 'twice_phase_frequency','monitor_absent','double_adc_rate','both_counts_double',
                 'hardware_twice_phase','hardware_positive_stuck','positive_chatter')
    rows = []
    for selector, nominal in ((120,60),(220,50)):
        cases = [(nominal,rate*(2 if s=='double_adc_rate' else 1),s) for s in scenarios]
        cases.extend((nominal*f,rate*g,'normal') for f in (.95,1.05) for g in (.99,1.01))
        for hz, actual_rate, scenario in cases:
            row = simulate(selector,hz,actual_rate,scenario,rate)
            rises = [x['time_s'] for x in row['edges'] if x['ready']]
            combined = [x['time_s'] for x in row['digital_and_hardware_edges'] if x['ready']]
            denied = ('no_negative_half','twice_phase_frequency','monitor_absent','double_adc_rate')
            if scenario in denied:
                assert not rises, row
            elif scenario=='both_counts_double':
                assert len(rises)==1 and rises[0]<dwell, row
            else:
                assert rises and rises[0]>=dwell, row
                if scenario in ('ready_late','charge_returns','between_sample_veto'):
                    cleared = {'ready_late':.8,'charge_returns':3.,'between_sample_veto':2.801003}[scenario]
                    assert len(rises)==1 and rises[0]>=cleared+dwell, row
                if scenario=='fault_after_ready':
                    assert len(rises)==2 and row['edges'][1]['ready'] is False
                    assert all(t>=5.7+dwell for t in rises[1:])
            if scenario in (*denied,'hardware_positive_stuck'):
                assert not combined, row
            else:
                assert combined and combined[0]>=dwell, row
                if scenario=='fault_after_ready':
                    assert len(combined)==2 and combined[-1]>=5.7+dwell, row
            rows.append(row)
    # Each tuple is (independent clear, direct request clock, start-qualified).
    # Once running, Q feedback keeps D high as the preamp leaves its low state.
    latch_cases = {
        'held_request': ([(1,0,0),(0,1,0),(0,1,1)], [0,0,0]),
        'valid_then_rail_rises': ([(1,0,0),(0,1,1),(0,0,0),(0,1,0)], [0,1,1,1]),
        'trip_then_held_request': ([(0,1,1),(1,1,0),(0,1,1)], [1,0,0]),
        'fresh_after_requalification': ([(0,1,1),(1,1,0),(0,0,0),(0,1,1)], [1,0,0,1]),
    }
    latch_traces = []
    for name, (points, expected) in latch_cases.items():
        q = previous_clock = False
        states = []
        for clear, clock, start_qualified in points:
            if clear:
                q = False
            elif clock and not previous_clock:
                q = q or bool(start_qualified)
            states.append(q)
            previous_clock = bool(clock)
        assert states==expected
        latch_traces.append(dict(case=name,inputs=points,run_permission=states))
    result = dict(checkpoint='CB-351',hardware_verified=False,complete_periods=CYCLES,
                  elapsed_sample_intervals=SAMPLES,nominal_sample_rate_Hz=rate,
                  assumed_sample_rate_error=RATE_ERROR,phase_threshold_V=.20,
                  shortest_sample_delay_s=SAMPLES/(rate*(1+RATE_ERROR)),
                  shortest_cycle_delay_s={v:CYCLES/(1.05*f) for v,f in ((120,60),(220,50))},
                  hardware_partial_first_cycle_bound_s={v:(CYCLES-1)/(1.05*f) for v,f in ((120,60),(220,50))},
                  counter='CD74HC4040E', phase_and_permission_latch='SN74HC74N',
                  input_logic='SN74HC02N', interface_gate='SN74LVC1G08DBVR',
                  manufacturer_sources=['https://www.ti.com/lit/ds/symlink/cd74hc4040.pdf',
                      'https://www.ti.com/lit/ds/symlink/sn74hc74.pdf',
                      'https://www.ti.com/lit/ds/symlink/sn74hc02.pdf',
                      'https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf'],
                  sources_sha256={n:sha256((SIM/n).read_bytes()).hexdigest() for n in names},
                  start_latch=latch_traces,rows=rows,
                  scope='Reference logic, not installed firmware. Use a fresh low-voltage and old-monitor-ready '
                        'qualification, an asynchronously captured invalid event and the independently observed '
                        'heater AC polarity. A separate socketable 5 V counter and two flip-flops veto the '
                        'explicit shared-software double-count fault. Hardware figures assume valid, non-overlapping '
                        'positive and negative outputs from CB-284 and a reset of sufficient width. '
                        'The qualifier authorizes a new start edge only; the separate CB-340 clear stops an active run. '
                        'True continuous analogue sensing, capture of the shortest harmful event, an independent '
                        'watchdog on loss of data, and actual power-on state still require verification.')
    (SIM/'preamp-restart-time.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
