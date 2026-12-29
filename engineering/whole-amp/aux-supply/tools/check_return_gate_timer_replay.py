"""Replay the CB-486 fixture with two 158k timer resistors and 30.1k clock-enable pulls."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from math import ceil
from pathlib import Path
from unittest.mock import patch

import check_return_dual_gate_sense as gate
import check_return_series_echo as echo
from check_return_retimed_echo import test_pair
from check_return_timer_startup import evaluate, checked, startup_events, brownout_events

OUT = gate.OUT
TIMER = 158000.
PULL = 30100.
TOTAL_SET_TOL = .002


def read(name):
    return json.loads((OUT/name).read_text())


def rerun(job):
    old, local_base, lib = job
    prev = old['fine']
    actual = []
    original = gate.prev.spice.load
    def install(net):
        edge = 'CLenable enable 0 1.5e-10'
        assert net.count(edge)==1
        net = net.replace(edge, 'CLenable enable 0 2.5e-10')
        actual.append(gate.prev.sha256(net.replace(str(lib),'TLV4041R1.lib').encode()).hexdigest())
        original(net)
    with patch.object(gate, 'ENABLE_PULL', PULL), patch.object(gate.prev.spice, 'load', install):
        pair = [gate.trace(lib,local_base,prev['fault'],prev['cap_F'],prev['sense_pF'],prev['local_V'],h*1e-6)
                for h in (old['coarse']['max_step_us'],prev['max_step_us'])]
    for r,signature in zip(pair,actual,strict=True):
        r['net_sha256'] = signature
        r['enable_external_load_pF'] = 250
    delta=max(abs(pair[0][n]-pair[1][n]) for n in ('ready_us','enable_us') if pair[1][n] is not None)
    return dict(coarse=pair[0],fine=pair[1],step_difference_us=delta,
                veto_paths_match=all((pair[1][n] is None)==(prev[n] is None) for n in ('ready_us','enable_us')))


def startup_tests(periods,widths,old):
    # LTC6993-2, POL=0: its output remains low until it accepts a rising
    # trigger after POR. Actual POR times can differ and are not guaranteed.
    results=[]
    for period,phase,a,b,w1,w2 in product((min(periods),max(periods)),(0.,.5,.99),
          (790.,1580.,3160.),(790.,1580.,3160.),(min(widths),max(widths)),(min(widths),max(widths))):
        def edge_after(t):
            return (ceil(t/period-phase)+phase)*period
        first=(edge_after(a),edge_after(b))
        valid=max(first)
        lost_source=valid+200
        last=(int(lost_source/period-phase)+phase)*period
        loss=last+min(w1,w2)
        restored=edge_after(loss+250.)
        events=[(0,'power applied',{},False),(50000,'separate bridge timer ready',{'ready':True},False),
            (200000,'ARM held before valid echo',{'arm':True},False),
            (valid*1000,'both timers first accept an edge',{'power_good':True},False),
            ((valid+4)*1000,'release ARM',{'arm':False},False),
            ((valid+10)*1000,'fresh ARM',{'arm':True},True),
            ((valid+15)*1000,'release ARM',{'arm':False},True),
            (loss*1000,'one timer expires',{'power_good':False},False),
            ((loss+3)*1000,'hold ARM during trip',{'arm':True},False),
            (restored*1000,'clock resumes',{'power_good':True},False),
            ((restored+3)*1000,'release held ARM',{'arm':False},False),
            ((restored+10)*1000,'fresh ARM after trip',{'arm':True},True)]
        checked(evaluate(events,1769.8))
        results.append((valid,loss-lost_source))
    for case in old['launches']:
        checked(evaluate(startup_events(case['timer_ready_ns'],case['power_good_offset_ns'],case['startup_fault'],case['timer_delay_ns']),case['timer_delay_ns']))
    for retains in (False,True):
        checked(evaluate(brownout_events(retains),old['delay_limits_ns'][1]))
    never=[(0,'off',{'ready':True},False),(100,'first early ARM',{'arm':True},False),
           (10000000,'release',{'arm':False},False),(20000000,'second ARM without clock',{'arm':True},False)]
    checked(evaluate(never,1769.8))
    return dict(two_timer_stagger_trials=len(results),new_first_both_valid_us=[min(r[0] for r in results),max(r[0] for r in results)],
                original_bridge_startup_cases=len(old['launches']),original_brownout_cases=2,no_returned_clock_control=True,
                nominal_POR_us=500*TIMER/50000,stagger_challenge_us=[790,1580,3160],held_ARM_cannot_start_after_recovery=True)


def typical_timer(r):
    width=8*r/50000*1e-6
    return 3.3*(8*7+4)*1e-12/width+3.3/500e3+2.2/r+50e-6+3.3*(8*5+18)*1e-12/width


def main():
    pa=argparse.ArgumentParser(description=__doc__);pa.add_argument('tlv4041r1',type=Path);args=pa.parse_args()
    lib=args.tlv4041r1.resolve();assert gate.prev.digest(lib)==gate.prev.MODEL_HASH
    old=read('return-dual-gate-sense.json');clock=read('return-series-echo.json');local=read('return-gate-brownout.json')
    original_pulse=test_pair(43.2,165.)['rows']
    periods=sorted({r['period_us'] for r in original_pulse})
    old_widths=sorted({r['width_us'] for r in original_pulse})
    assert [min(old_widths),max(old_widths)]==clock['conditions']['independent_timer_width_us']
    # Include a specific 0.1% initial / 10 ppm per °C part. From 25 °C
    # to -40 °C or +85 °C: <=0.165% initial plus temperature; allow 0.2% total.
    widths=sorted(8*TIMER/50000*gain*r for gain,r in product((.956,1.044),(1-TOTAL_SET_TOL,1+TOTAL_SET_TOL)))
    reference=test_pair(43.2,158.)['rows']
    single_percent_widths=sorted({r['width_us'] for r in reference})
    flight=4*echo.HOP_US+2*gate.GATE_DELAY
    direct_tail=local['candidate']['unchanged_central_path_estimate_us']
    delay=direct_tail-echo.HOP_US+flight
    tails=[delay+(n+1)*max(widths) for n in range(4)]
    predecessor_open=next(r['after_open_us'] for r in old['open_outputs'] if r['node']=='clock enable' and r['cap_pF']==250 and r['extra_edges']==2)
    assert abs(predecessor_open-(gate.open_time(33200,.5e-6,250,gate.GATE_LOW,2.52)+delay+3*max(old_widths)))<1e-8
    open_cases=[dict(node='clock enable',pF=cap,edges=n,us=gate.open_time(PULL,.5e-6,cap,gate.GATE_LOW,2.52)+tails[n]) for cap,n in product((100,150,250),range(4))]
    worst_open=next(r['us'] for r in open_cases if r['pF']==250 and r['edges']==2)
    new_shunt=old['local_supply']['minimum_shunt_at_floor_A']-2.52/.99*(1/PULL-1/33200)
    with ProcessPoolExecutor(max_workers=3) as workers:
        analog=list(workers.map(rerun,[(r,local,lib) for r in old['cases']]))
    worst_enable=max(r['fine']['enable_us'] for r in analog if r['fine']['enable_us'] is not None)
    worst_direct=max(r['fine']['ready_us']+direct_tail for r in analog if r['fine']['ready_us'] is not None)
    faults=echo.waveform_cases(periods,widths)
    classifications=all((r['wiring'],r['interruption'],r['timers'],r['no_timer_veto_by_170us'],r['total'])==
                        (s['wiring'],s['interruption'],s['timers'],s['no_timer_veto_by_170us'],s['total'])
                        for r,s in zip(faults,clock['faults'],strict=True))
    late=echo.late_edges(widths)
    bridge_path=OUT.parents[1]/'simulation/return-timer-startup.json';bridge=json.loads(bridge_path.read_text())
    launch=startup_tests(periods,widths,bridge)
    usable=min(widths)-max(periods)-flight
    checks={'250pF_open_two_edges':worst_open<100,'loaded_two_extra_edges':max(worst_direct,worst_enable+tails[2])<100,
        'three_extra_edges_fail_control':worst_enable+tails[3]>100 and open_cases[-1]['us']>100,'healthy_worst_period':usable>0,
        'same_analog_fault_classification':all(r['veto_paths_match'] for r in analog),'all_pairs_converged_to_0p15us':max(r['step_difference_us'] for r in analog)<.15,
        'same_timer_fault_classification':classifications, 'normal_shunt_above_80uA':new_shunt>80e-6,
        'timer_allowance_each':typical_timer(TIMER)<240e-6,'central_branch_allocation':clock['normal_timing_branch']['total_A']<=.0022,
        'first_valid_echo_and_fresh_arm':launch['held_ARM_cannot_start_after_recovery']}
    sources=[Path(__file__),Path(gate.__file__),Path(echo.__file__),Path(__file__).with_name('check_return_retimed_echo.py'),
             bridge_path,OUT.parents[1]/'tools/check_return_timer_startup.py',
             *(OUT/n for n in ('return-gate-brownout.json','return-series-echo.json','return-dual-gate-sense.json','return-clock-power.json'))]
    result=dict(checkpoint='CB-486 timer replay',hardware_verified=False,passed=all(checks.values()),checks=checks,
        sources_sha256={**{p.name:gate.prev.digest(p) for p in sources},'TLV4041R1.lib':gate.prev.MODEL_HASH},
        sources=['https://www.analog.com/media/en/technical-documentation/data-sheets/ltc6993-6993-1-6993-2-6993-3-6993-4.pdf','https://www.te.com/en/product-9-1879140-0.html','https://www.ti.com/lit/zip/SNVMC86'],
        common_gate_boundary_V=old['common_gate_boundary_V'],previous_250pF_open_two_edges_us=predecessor_open,
        candidate_250pF_open_two_edges_us=worst_open,margin_us=100-worst_open,
        worst_direct_us=worst_direct,worst_clock_gated_us=[worst_enable+x for x in tails],
        worst_enable_us=worst_enable,open_cases=open_cases,direct_ready_open_250pF_us=max(r['after_open_us'] for r in old['open_outputs'] if r['node']=='direct READY'),
        timer_SET_ohm=TIMER,timer_SET_total_tolerance=TOTAL_SET_TOL,initial_and_temperature_tolerance=.00165,
        local_enable_pulldown_ohm=PULL,local_pulldown_tolerance=.01,original_clock_set_ohm=43200,
        period_us=[min(periods),max(periods)],width_at_0p1percent_us=[min(single_percent_widths),max(single_percent_widths)],
        width_at_0p2percent_us=[min(widths),max(widths)],path_variation_us=flight,healthy_slack_us=usable,
        maximum_accepted_trigger_interval_us=min(widths),max_normal_returned_interval_us=max(periods)+flight,
        min_high_or_low_us=.49*min(periods)-flight,original_jitter_fraction=.01,ordinary_oscillator_allowance_fraction=.03,
        missed_whole_clock_expires_min_even_with_widest=2*min(periods)-flight>max(widths),
        near_deadline_open_capacitance_pF=(100-tails[2])/gate.open_time(PULL,.5e-6,1,gate.GATE_LOW,2.52),
        local_shunt_at_15p75_A=new_shunt,empty_at_20V_A=old['local_supply']['empty_at_20V_A'],
        empty_at_20V_one_upper_short_A=old['local_supply']['empty_with_one_top_short_at_20V_A'],
        original_and_revised_typical_timer_A=[typical_timer(165000),typical_timer(TIMER)],
        allocated_timer_A_each=.000240,central_branch_A=clock['normal_timing_branch']['total_A'],
        analog=analog,worst_pair_step_difference_us=max(r['step_difference_us'] for r in analog),fault_waveforms=sum(r['total'] for r in faults),
        late_replays=sum(r['independent_replays'] for r in late),timer_faults=faults,arm=launch,
        scope='Both comparator outputs include 250 pF added at the driven pin. For a wire open, capacitance is total at the floating receiving pin. Late edges counted at the final timer input. 15 pF limit remains on fast clock outputs. Timers, logic levels, jitter, capacitor load, startup/rearm and the central sum still need instrumented confirmation. No hardware measurements.')
    (OUT/'return-gate-timer-replay.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print(result['passed'],checks)
    for k in ('previous_250pF_open_two_edges_us','candidate_250pF_open_two_edges_us','worst_clock_gated_us','healthy_slack_us','arm'):print(k,result[k])


if __name__=='__main__':
    main()
