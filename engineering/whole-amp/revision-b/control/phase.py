"""Test a two-level clock comparison without raising the isolation link rate."""
from itertools import product
from pathlib import Path
from math import log
from hashlib import sha256
import json
import enable as e
from check_return_wire_response import pad_open_us

OUT=e.REV/'evidence'
WIRE=e.read('return-wire-response.json')
OLD=e.OLD
V=3.3*1.015
HCS=.052
TI=7.181043144645609
TRIP=TI+HCS     # one final 4-input AND + backed supervisor estimate
DIRECT=TRIP+HCS+e.echo.HOP_US
PHASE=.1       # reserve for local divider, sampling logic, phase taps and flags
FLIGHT=4*e.echo.HOP_US+2*e.gate.GATE_DELAY
WIDTH=OLD['width_at_0p2percent_us']
TARGET=100.
CENTRAL=249e3
TIMER_PULL=100e3
TAP=330e3
SET=105e3


def period(set_ohm, div, stages):
    # LTC6900 f = 10 MHz * 20k / (N*Rset). Same +/-3% device and 1% period stress as CB-486.
    return sorted(set_ohm*div*stages/200000*factor*jitter/osc
        for factor,jitter,osc in product((.998,1.002),(.99,1.01),(.97,1.03)))


def configurations():
    # Evaluate the timer-only solution even when the link current would be unknown.
    fast=[]
    for clock,timer in product((30100.,30900.,31600.,32400.,33200.,34000.,43200.),(113e3,115e3,118e3,121e3,124e3,130e3,158e3)):
        p=period(clock,100,1)
        w=[8*timer/50e3*f for f in (.956*.998,1.044*1.002)]
        deadline=e.gate.open_time(30100,.5e-6,250,.6,2.52)+FLIGHT+TRIP+4*w[1]
        fast.append(dict(clock_ohm=clock,timer_ohm=timer,margin_us=w[0]-max(p)-FLIGHT,
          max_bit_rate=2e6/min(p),permission_us=deadline))
    assert not any(x['margin_us']>0 and x['max_bit_rate']<=100000 and x['permission_us']<=TARGET for x in fast)
    # Scope the alternative phase reference to the last legitimate rising edge.
    choices=[]
    off=e.gate.open_time(e.GATE_R,.5e-6,15,.6,2.52)
    for divide in (2,4,8):
        for setting in (102e3,105e3,107e3,110e3):
            set_ohm=setting*4/divide
            p=period(set_ohm,10,divide)
            sample=(.49*min(p)/divide-PHASE, .51*max(p)/divide+PHASE)
            to_perm=off+4*max(p)+sample[1]+TRIP+PHASE
            hz=2e6/min(p)
            choices.append(dict(set_ohm=set_ohm,divide=divide,period_us=[min(p),max(p)],
                     bit_rate=hz,window_us=sample,latest_us=to_perm,meets=to_perm<TARGET and hz<=100000 and sample[0]>FLIGHT+.005))
    return fast,choices


def loads(f):
    previous=OLD['central_branch_A']
    adjusted=previous-4*V/(.99*47500)+6*V/(.99*CENTRAL)+2*V/(.99*TIMER_PULL)
    additions={
        'parallel_sample_pulls_A':3*V/(.99*TAP),
        'more_HCS_inputs_A':4e-6,
        'five_packages_static_A':5e-6,
        'sixteen_inputs_A':8e-6,
        # Allow 5 pF at the oscillator. Allow 15 pF on the inverted oscillator, half rate,
        # divided output, two phase clocks, final clock and timer A. Keep previous sums as well.
        'external_load_A':V*f*(5*4+15*(4+2+1+1+1+1+1))*1e-12,
        # Reserve 10 pF internal per section, independent of typical values.
        'internal_load_A':V*f*10e-12*(4+2+4+1+4+1+1+1+4),
        'fanout_change_A':V*135e-12*(f-e.read('return-clock-power.json')['budget']['frequency_Hz'])}
    limit=.00220
    total=adjusted+sum(additions.values())
    assert total<limit
    options=[]
    for pull in [150e3,180e3,200e3,220e3,CENTRAL,270e3,301e3,330e3]:
        worst=total+6*V/.99*(1/pull-1/CENTRAL)
        pad=pad_open_us(pull,15)+TRIP+HCS
        options.append(dict(pull_ohm=pull,spare_A=limit-worst,pad_us=pad,headroom_us=WIRE['remaining_two_edge_us']-pad))
    # Select the first value listed with 20 uA reserve and 1 us of separate open-pad margin.
    assert next(x['pull_ohm'] for x in options if x['spare_A']>=20e-6 and x['headroom_us']>=1)==CENTRAL
    # Check the direct guard with the earlier 47.5k pulls as a separate control.
    trial=previous+e.load()['central_added_static_A']
    assert trial>limit
    cases=[]
    for r in [47500.,82000.,100e3,150e3,180e3,220e3,CENTRAL,270e3,330e3]:
        cases.append(dict(R=r,dc_open_V=r*1.01*1e-6,high_source_A=V/(r*.99)+1e-6,
            open_15pF_us=pad_open_us(r,15)+TRIP+HCS,open_50pF_us=pad_open_us(r,50)+TRIP+HCS))
    # Final load on the tap wire is specified for both polarities. In PLAY each FF has
    # an individual D connection with its own pulldown. Challenge the low sample separately.
    return dict(sweep=options,previous_A=previous,direct_only_A=trial,replaced_pulls_A=adjusted,
         additions=additions,total_A=total,available_A=limit-total,load_limit_A=limit,
         raw_floor_at_limit_V=16-limit*5100*1.01,
         flag_inputs=cases,shunt_A=e.load()['shunt_A_at_15p75V'],
         local_after_extra_5uA_A=e.load()['shunt_A_at_15p75V']-5e-6,
         tap_pulled_offset_V=TAP*1.01*.5e-6,
         pin_total_max_pF=15,oscillator_max_pF=5,
         first_HCS_output_A=V/(CENTRAL*.99)+1e-6)


def level_check():
    # Inverting toggle divider followed by D samples of the return on alternate phases.
    runs=0
    for a,b,delayed,h,l in product((0,1),repeat=5):
        transitions=[]
        for i in range(40):
            a=1-a
            old=b
            if a:b=1-b
            if b!=old:transitions.append(i)
            if delayed!=b:
                delayed=b
                if delayed:h=b
                else:l=b
            if i>=4:assert h and not l
        assert all(y-x==2 for x,y in zip(transitions,transitions[1:]))
        runs+=1
    states=0
    allowed=0
    for flags in product((0,1),repeat=8):
        ready_a,ready_b,enable_a,enable_b,t1,t2,h,l=flags
        level=h if not l else 0
        group=ready_a and ready_b and enable_a and enable_b
        active=group and t1 and t2 and level
        if active:
            assert flags==(1,1,1,1,1,1,1,0)
            allowed+=1
        states+=1
    assert allowed==1
    return dict(divider_initial_states=runs,flag_states=states,allowed=allowed,settling_input_cycles=5)


def late_samples(p):
    # An arbitrary false sequence can choose any levels between samples. To survive two
    # consecutive high samples it must show low between them and supply another rising edge.
    # Treat the high sample belonging to the last valid launch as free.
    cases=[]
    for extra in range(5):
        stats=[]
        for pattern in product((0,1),repeat=10):
            last=1
            rising=0
            for i,value in enumerate(pattern,1):
                if not last and value:rising+=1
                if rising>extra:break
                if value!=(1-i%2):break
                last=value
            stats.append(i)
        assert max(stats)==2*(extra+1)
        cases.append(dict(extra=extra,sequences=len(stats),latest_mismatch_half_period=max(stats),
                  latest_us=PHASE+max(p)*(max(stats)/2+.51/4)+PHASE+TRIP))
    return cases



def recheck_sampler(p):
    # Timer A takes the final return sampled at 4x. Timer B always sees the unsampled return.
    # Inhibit new A triggers when the source stops. Check every start level and phase.
    counts=0
    widths=[]
    raw_widths=[]
    recovery=[]
    for period,ratio,flight,preset in product(p,(.49,.51),(0.,FLIGHT),(0,1)):
        a=period/4
        edges=[(i*period/2+flight,i%2==0) for i in range(20)]
        data=preset
        accepted=[]
        for k in range(40):
            clock=(k+ratio)*a
            value=next(y for x,y in reversed(edges) if x<clock)
            if value and not data:accepted.append(clock)
            data=value
        widths.extend(y-x for x,y in zip(accepted,accepted[1:]))
        assert len(accepted)==10-preset
        raw_widths.append(period)
        # Apply a stop to the 4x clock at a 1/32 phase increment.
        # A last opposite edge may occur at the break. Allow one final sample either way.
        for frac,level,trailing,width in product(range(32),[0,1],range(5),WIDTH):
            now=period*(4+frac/32)
            last=max(x for x in accepted if x<=now)
            frozen=now if level else last
            # Generate the late high intervals at B. A receives no new rising edge
            # because its sample clock is now static. Expiry of either working timer trips.
            after=[now+k*(width-.001) for k in range(1,trailing+1)]
            trip_A=frozen+width+PHASE
            trip_B=(after or [now])[-1]+width
            timeout=min(trip_A,trip_B)+TRIP-now
            recovery.append(timeout)
            assert timeout<100
            counts+=1
    assert abs(max(widths)-max(p))<1e-9 and abs(min(widths)-min(p))<1e-9
    worst=max(recovery)
    return dict(cases=counts,clocks='A on negative 4x reference, B direct. Zero to four return edges after reference stop cannot clock A.',
      measured_in_event_model_us=[min(widths),max(widths)],reference_lost_worst_us=worst,
      bias_on_open_trigger_us=e.gate.open_time(750000,1e-6,15,.30*3.3*.985,V),
      A_receives_two_false_triggers_after_stop_us=worst+2*max(WIDTH),
      A_receives_three_false_triggers_after_stop_us=worst+3*max(WIDTH),
      limitation='Additional pickup directly at both timer trigger pins or a failed A timer together with master loss can bypass this change.')

def summarize():
    fast,choices=configurations()
    selected=next(x for x in choices if x['divide']==4 and x['set_ohm']==SET)
    assert selected['meets']
    p=period(SET,10,4)
    result=json.loads((OUT/'enable.json').read_text())
    late=late_samples(p)
    phase_trip=late[3]['latest_us']
    assert phase_trip<100<late[4]['latest_us']
    stub=e.gate.open_time(e.GATE_R,.5e-6,15,.6,2.52)
    off250=e.gate.open_time(e.COMBINED,1.5e-6,250,.6,2.52)
    static=e.gate.open_time(200e3,1e-6,250,.3*2.52,2.52)+DIRECT
    estimates=dict(common_250_us=off250+DIRECT,gate_stub_us=stub+phase_trip,
         failed_C_and_three_extra_after_common_us=off250+phase_trip,
         C_stub_us=e.gate.open_time(e.TAP_R,1e-6,15,.6,2.52)+DIRECT,
         phase_open_us=pad_open_us(CENTRAL,15)+TRIP,
         ready_local_250_us=static,ready_central_15_us=pad_open_us(CENTRAL,15)+HCS+TRIP,
         timer_input_50_us=pad_open_us(TIMER_PULL,50)+TRIP,
         direct_comparator_us=result['max_falling_us']-e.AUDIO-e.LOGIC_GUARD+DIRECT,
         only_timer_two_us=off250+FLIGHT+TRIP+3*max(WIDTH),
         only_timer_three_us=off250+FLIGHT+TRIP+4*max(WIDTH),
         phase_3_us=phase_trip,phase_4_us=late[4]['latest_us'],
         both_direct_master_stopped_with_3_extra_us=FLIGHT+TRIP+4*max(WIDTH),
         both_direct_master_stopped_with_2_extra_us=FLIGHT+TRIP+3*max(WIDTH))
    for k,v in estimates.items():
        assert (v>100)==(k in {'only_timer_three_us','phase_4_us','both_direct_master_stopped_with_3_extra_us',
             'failed_C_and_three_extra_after_common_us'}),(k,v)
    new_loads=loads(1e6/min(p))
    assert new_loads['first_HCS_output_A']<=20e-6
    assert max(estimates[k] for k in ('phase_open_us','ready_central_15_us','timer_input_50_us'))<WIRE['remaining_two_edge_us']
    assert 0<estimates['timer_input_50_us']<WIRE['remaining_two_edge_us']
    assert min(WIDTH)>max(p)+FLIGHT+.05 and max(WIDTH)<2*min(p)-FLIGHT-.05
    assert selected['window_us'][1]<.49*min(p)-FLIGHT
    assert selected['window_us'][0]>FLIGHT+.005
    assert estimates['gate_stub_us']<100
    previous=e.read('return-series-echo.json')
    widths=sorted(8*158000/50000*a*b for a,b in product((.956,1.044),(.998,1.002)))
    trials=e.echo.waveform_cases(p,widths)
    for r,ref in zip(trials,previous['faults'],strict=True):
        assert all(r[k]==ref[k] for k in ('wiring','interruption','timers','no_timer_veto_by_170us','total'))
    start=e.replay.startup_tests(p,widths,json.loads((e.REV.parent/'simulation/return-timer-startup.json').read_text()))
    proof=dict(hardware_verified=False,clock_set_ohm=SET,divider=10,post_divider=4,
        source='RN73C1J105KBTDF at 0.1% and 10 ppm/K. Use 0.2% total. Keep the 158k timers.',
        assumptions='Two separate sample windows. The central reference continues during a link fault. Count all extra rising edges at OUTB of B. Hold until fresh ARM. Reject asynchronous sampling, threshold or current failures on the fixture.',
        direct_inputs=dict(ready_outC_phase_and_DC_flag_ohm=CENTRAL,timer_outputs_ohm=TIMER_PULL,
                           data_taps_ohm=TAP,central_clock_FF_max_pF=15),
        fixture_sha256={x.name:sha256(x.read_bytes()).hexdigest() for x in (
            Path(__file__),OUT/'enable.json',Path(e.echo.__file__),Path(e.replay.__file__),
            e.AUX/'results/return-wire-response.json',e.AUX/'results/return-gate-timer-replay.json')},
        sampler=recheck_sampler(p),logic=level_check(),edges=late,fast_clock_screen=fast,phase_screen=choices,selected=selected,
        hop_us=FLIGHT,logic_allowance_per_end_us=PHASE,estimated_HCS_each_us=HCS,
        earliest_capture_setup_us=selected['window_us'][0]-FLIGHT-.005,
        healthy_margin_us=min(WIDTH)-max(p)-FLIGHT-.05,
        errors_us=estimates,power=new_loads,timer_waveforms=sum(r['total'] for r in trials),
        timer_groups=trials,startup=start)
    print(selected,estimates,new_loads['total_A'],proof['timer_waveforms'])
    (OUT/'phase.json').write_text(json.dumps(proof,allow_nan=False,indent=2)+'\n')


if __name__=='__main__':
    summarize()
