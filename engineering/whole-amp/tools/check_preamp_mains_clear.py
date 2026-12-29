"""Check the physical run-clear inputs and replay the saved Hammond loss decisions."""
from hashlib import sha256
import json
from math import log
from pathlib import Path

SIM = Path(__file__).resolve().parents[1] / "simulation"


def receiver_limits():
    # Bound two 5 V source lines separately. Reserve an extra source-side
    # 100 k pull-down and 20 uA for the existing users of either signal.
    supply = 4.75
    pull_up, series, remote, local = 5600*1.01, 1000*1.01, 100000*.99, 47000*.99
    source_load, input_load = 20e-6, 10e-6
    source = ((supply / pull_up - source_load - input_load * local / (local + series))
              / (1 / pull_up + 1 / remote + 1 / (local + series)))
    receive = (source - series * input_load) * local / (local + series)
    local_max = 47000 * 1.01
    disconnected = local_max * input_load
    capacitance = 200e-12
    low = .50 + series * input_load
    open_time = local_max * capacitance * log((5.25 - disconnected) / (.70 - disconnected))
    driven_time = series * capacitance * log((5.25 - low) / (.70 - low))
    hard_high = 3.3*.98 - 10000*1.01*25e-6
    sink = 5.25/(5600*.99) + input_load + source_load
    assert source > .7*5.25 and receive > 2.74 and hard_high > 2.74
    assert max(low, disconnected) < .70 and driven_time < 1e-6 and open_time < 35e-6
    assert sink < .001 and 3.3*1.02/(10000*.99) + 25e-6 < .001
    return dict(source_5V_high_min_V=source, receiver_high_min_V=receive,
                driven_low_max_V=low, open_input_max_V=disconnected, capacitance_limit_F=capacitance,
                driven_fall_to_0p7_s=driven_time, open_fall_to_0p7_s=open_time,
                source_max_sink_A=sink, old_raw_high_min_V=hard_high,
                old_raw_sink_max_A=3.3*1.02/(10000*.99)+25e-6, old_raw_leak_budget_A=25e-6)


def logic(events, revised=True, stuck=None):
    """Each event gives main, control, old guard, request and start qualification."""
    q = False
    previous = False
    result = []
    for main, five, old, request, qualification in events:
        proofs = main and five
        old_buffered = old or stuck == 'old_buffer_high'
        clear_released = (old_buffered and proofs) if revised else old
        if stuck == 'clear_gate_high':
            clear_released = True
        if not clear_released:
            q = False
        elif request and not previous:
            q = q or qualification
        if stuck == 'q_high':
            q = True
        arm = q and (proofs or not revised)
        enable = old and arm
        result.append(dict(q=q, enable=enable))
        previous = request
    return result


def fault_trace(main=True, five=True, old=True):
    # A held request at the instant of loss, recovery with the same request,
    # then a fresh early request and finally a fresh qualified request.
    return [(1,1,1,0,0), (1,1,1,1,1), (main,five,old,1,0),
            (1,1,1,1,0), (1,1,1,0,0), (1,1,1,1,0), (1,1,1,0,1), (1,1,1,1,1)]


def main():
    files = ('main-loss-latch.json', 'rectified-loss-backup.json', 'preamp-cut-driver.json')
    loss, backup, drive = [json.loads((SIM / name).read_text()) for name in files]
    receiver = receiver_limits()
    # The 3 us receiver & logic trial is added to the complete old off path,
    # including its 5 us logic budget. It is a design allocation at the branch.
    local = 3e-6 + sum(drive['timing_trial_s'].values())
    rows = []
    for row in loss['rows']:
        held = row['held']
        sensed = row['detectors']['working']['late']['first_clear_s']
        trace = fault_trace(main=sensed is None)
        old, new = logic(trace, revised=False), logic(trace)
        assert all(point['enable'] for point in old[1:])
        assert new[2]['enable'] == (sensed is None) and new[3]['enable'] == (sensed is None)
        assert new[5]['enable'] == (sensed is None) and new[-1]['enable']
        rows.append(dict(selector_V=held['mains_V'], line_scale=row['line_scale'],
                         phase_deg=held['phase_deg'], profile=held['profile'], gap_s=held['gap_s'],
                         detector_s=sensed, revised_gate_off_trial_s=None if sensed is None else sensed+local,
                         old_enabled_at_return=old[3]['enable'], revised_enabled_at_return=new[3]['enable'],
                         held_one_cycle_Arms=held['winding_one_cycle_A']))
    independent = [dict(selector_V=row['nominal_V'], phase_deg=row['phase_deg'],
                        detector_s=row['clear_s']['late'], revised_gate_off_trial_s=row['clear_s']['late']+local)
                   for row in backup['rows']]
    for row in independent:
        assert row['revised_gate_off_trial_s'] < .020
    controls = {}
    for name, signals in {'main_only':(0,1,1), 'control_5V_only':(1,0,1),
                          'overvoltage':(1,1,0), 'complete_loss':(0,0,0)}.items():
        results = logic(fault_trace(*signals))
        assert [p['enable'] for p in results] == [False,True,False,False,False,False,False,True]
        controls[name] = results
    nuisance = logic(fault_trace())
    assert all(point['enable'] for point in nuisance[1:])  # rail normally rises above the restart threshold
    failures = {}
    for failure in ('old_buffer_high','clear_gate_high','q_high'):
        failures[failure] = {key: logic(fault_trace(*signals), stuck=failure)[2:4]
                             for key, signals in {'main':(0,1,1),'old_trip':(1,1,0)}.items()}
        assert all(not pair[0]['enable'] for pair in failures[failure].values())
    result = dict(checkpoint='CB-357', hardware_verified=False, receiver=receiver, rows=rows,
                  independent=independent, backup_envelope_trial_s=backup['chosen']['latest_clear_s']+local,
                  local_off_trial_s=local, five_volt_off_trial_s=100e-6+local,
                  controls=controls, single_stuck_at_fault_and_recovery=failures,
                  starting_only_condition_while_running=nuisance,
                  source_sha256={name:sha256((SIM/name).read_bytes()).hexdigest() for name in files},
                  scope='Digital loss decisions come from the saved winding waveforms. The detector must '
                        'assert long enough for the loaded pins; allocate at least 5 us at the harness. '
                        'Allocated thresholds, capacitance, sink voltage, hot leakage, supervisor response, '
                        'loaded turn-off and socket faults require a prototype. The run circuit only sees '
                        'interruptions detected by its inputs. No credit for a pulse which never asserts.')
    (SIM / 'preamp-mains-clear.json').write_text(json.dumps(result, indent=1, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
