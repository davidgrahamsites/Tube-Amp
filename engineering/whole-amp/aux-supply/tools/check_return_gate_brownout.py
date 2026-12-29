"""CB-484. Test the independent READY branch while its clock stays powered."""
import argparse
from hashlib import sha256
from itertools import product
import json
from math import exp, log
from pathlib import Path

import numpy as np
from screen_envelope import spice

MODULE = Path(__file__).resolve().parents[1]
OUT = MODULE/'results'
MODEL_HASH = '6024b59e78ae6707eb776afd04676b66a458e11bcebb05d58fa346794cf38183'
TOP = (95300.,97600.)
BOT = 15000.  # two independent 30k resistors in parallel
PULL = 47500.
LEAK = 25e-9  # installed comparator input plus contamination, either polarity
FALL = (1.168,1.192)
RISE = (1.188,1.212)
FLOOR = 15.75
DELAY_TO_START = 20e-6


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def elapsed(high, low, cap, current, resistor):
    return cap*resistor*log((high+current*resistor)/(low+current*resistor))


def crossing(t,w,threshold):
    hits=np.flatnonzero((w[1:]<=threshold)&(w[:-1]>threshold))
    assert len(hits)>=1, (threshold,min(w),max(w))
    n=hits[0]
    return float(t[n]+(t[n+1]-t[n])*(w[n]-threshold)/(w[n]-w[n+1]))


def run(model, healthy, cap, load, preload, total_c, sense_c, step, supply):
    # Voltage replay retains the full prior 3 mA active-load allowance.
    # The operating 2.5 V regulator is checked independently by KCL.
    # 150 pF external OUT load and ~93.6 pF inside the TI macromodel are distinct.
    fall=(1+sum(TOP)/BOT)*1.18
    finish=DELAY_TO_START+elapsed(healthy,FLOOR-.05,cap,load,preload)
    source=f'({healthy}+{load*preload})*exp(-max(time-{DELAY_TO_START},0)/{preload*cap})-{load*preload}'
    net=f'''TLV4041R1 slow loss with valid local logic
.lib "{model}"
Vlogic vcc 0 {supply}
Bgate gate 0 v={source}
Rt1 gate tap {TOP[0]}
Rt2 tap sense {TOP[1]}
Rb1 sense 0 30k
Rb2 sense 0 30k
Csense sense 0 {sense_c*1e-12}
Xcmp sense vcc 0 ready TLV4041R1
Rpull ready 0 {PULL}
Cready ready 0 {total_c*1e-12}
.options reltol=0.0002
.end'''
    spice.load(net)
    try:
        spice.cmd('save v(gate) v(sense) v(ready)')
        spice.cmd(f'tran {step} {finish} 0 {step}')
        t,g,s,o=[np.asarray(spice.vector(k)) for k in ('time','v(gate)','v(sense)','v(ready)')]
        assert t[-1]>=finish-1e-12 and o[0]>.7*supply and o[-1]<.3*supply
        trip=crossing(t,g,fall); input_trip=crossing(t,s,1.18); ready=crossing(t,o,.3*supply)
        assert abs(trip-DELAY_TO_START-elapsed(healthy,fall,cap,load,preload))<.002e-6
        return dict(cap_F=cap,logic_V=supply,ready_external_pF=total_c,sense_external_pF=sense_c,
                    max_step_us=step*1e6,raw_threshold_after_loss_us=1e6*(trip-DELAY_TO_START),
                    pin_lag_us=1e6*(input_trip-trip),comparator_output_delay_us=1e6*(ready-input_trip),
                    threshold_to_valid_READY_us=1e6*(ready-trip),
                    initial_ready_V=float(o[0]),final_ready_V=float(o[-1]),
                    net_sha256=sha256(net.replace(str(model),'TLV4041R1.lib').encode()).hexdigest())
    finally:
        spice.cmd('destroy all');spice.cmd('remcirc')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('tlv4041r1',type=Path)
    lib=parser.parse_args().tlv4041r1.resolve();assert digest(lib)==MODEL_HASH
    files={key:OUT/f'return-{key}.json' for key in ('ready-link','island-threshold','series-echo','wire-response')}
    j={k:json.loads(v.read_text()) for k,v in files.items()}
    old=j['island-threshold'];clock=j['series-echo']['conditions']
    cap=old['assumptions']['cap_F'];load=old['assumptions']['total_active_A'];rr=old['assumptions']['preload_ohm']
    healthy=old['healthy_range_V'][0]
    mintrip=old['trip_range_V'][0]
    period=clock['clock_period_us']; deadline=clock['command_deadline_us']
    sensor=max(a['detector_sim_us'] for a in j['wire-response']['paths']['both'] if a['break_at']=='one AND input')
    central=clock['hop_allocation_us']+j['wire-response']['gate_delay_assumption_us']+sensor
    # Worst local supply under the full CB428 pull-up load. Includes 1 µA
    # output leakage/echo load and the tested 50 kHz, 15 pF drive.
    vcc=2.52
    fixed=48.3e-6+1e-6+vcc*15e-12*50e3
    feed=51100*1.01
    old_demand=fixed+vcc/(PULL*.99)
    old_hold_v=vcc+feed*(old_demand+80e-6)
    old_end=elapsed(mintrip,old_hold_v,cap,load,rr)*1e6
    def thresholds(v):
        return [(1+ra/rb)*ref+leak*ra for a,b,ref,leak in
                product((.999,1.001),(.999,1.001),v,(-LEAK,LEAK))
                for ra,rb in [(sum(TOP)*a,BOT*b)]]
    falls=thresholds(FALL);rises=thresholds(RISE)
    new_demand=fixed+vcc/(PULL*.99)+1e-6+10e-6  # READY leakage, comparator + bypass leakage allowance
    shunt=(FLOOR-vcc)/feed-new_demand
    empty=20/(.99*51100)+20/(.999*(sum(TOP)+BOT))+LEAK
    assert shunt>80e-6 and empty<500e-6 and min(falls)>FLOOR and max(rises)<healthy
    timing=[]
    for c,supply,sense,ready in product((cap,4.7e-6),(2.48,2.52),(5,50),(15,150)):
        rows=[run(lib,healthy,c,load,rr,ready,sense,h,supply) for h in (.1e-6,.05e-6)]
        tol=abs(rows[0]['threshold_to_valid_READY_us']-rows[1]['threshold_to_valid_READY_us'])
        assert tol<.10 and rows[1]['threshold_to_valid_READY_us']+central<deadline
        timing.append(dict(coarse=rows[0],fine=rows[1],difference_us=tol,
                           estimated_to_permission_us=rows[1]['threshold_to_valid_READY_us']+central))
    # Fault at the output pin, remaining pull(s) on the receiver's side. For
    # an output bond open, the installed C includes retained pin and wiring C.
    opens=[]
    for c,v in product((15.,50.,150.,250.),(2.48,2.52)):
        low=.3*v; sink=1e-6; resistance=PULL*1.01; final=resistance*sink
        t_to_low=resistance*c*1e-12*log((v-final)/(low-final))*1e6
        # Same faulty original sensor and no other ground return than 330k.
        up=47500*1.01;down=330e3*.99
        stuck_high=v*down/(up+down)-1.3e-6*(up*down/(up+down))
        assert final<low and stuck_high>.7*v
        opens.append(dict(total_floating_pF=c,logic_V=v,old_open_equilibrium_V=stuck_high,
                          new_open_equilibrium_V=final,open_to_valid_LOW_us=t_to_low,
                          estimated_open_to_permission_us=t_to_low+central))
    # Sufficient physics for a stale-READY fault: keep real regulated logic
    # through this point. Past this point, lack of a regulation guarantee
    # gives no upper bound on when the clock actually ceases.
    span=elapsed(mintrip,FLOOR,cap,load,rr)*1e6
    assert abs(span-clock['previous_rail_window_us'])<1e-7 and old_end>span
    guard={}
    for name,rt,rb in [('healthy',sum(TOP),BOT),('95.3k upper short',TOP[1],BOT),
                       ('97.6k upper short',TOP[0],BOT),('one 30k lower open',sum(TOP),30000.)]:
        lo=FLOOR*(.999*rb)/(.999*rb+1.001*rt)-LEAK*rb
        hi=20*(1.001*rb)/(1.001*rb+.999*rt)+LEAK*rb
        guard[name]=dict(minimum_sense_at_15p75_V=lo,maximum_sense_at_20V=hi,within_input_ceiling=hi<5.5,
                         false_healthy_possible_at_floor=lo>min(FALL))
    # Test a regulator fault that leaves the island at a fixed low voltage.
    # The input and output side of each isolator remain correctly powered.
    shelf=15.70
    shelf_shunt=(shelf-vcc)/feed-old_demand
    plateau=[]
    for p_us,width in product(period,clock['independent_timer_width_us']):
        edges=np.arange(-p_us,1000+p_us,p_us)
        assert np.max(np.diff(edges))<width and shelf_shunt>80e-6
        plateau.append(dict(period_us=p_us,timer_width_us=width,elapsed_us=1000,
            accepted_edges_in_observation=int(np.count_nonzero((edges>=0)&(edges<=1000))),
            timer_timeout=False,permission_if_READY_stuck_high=True))
    fault_logic={
        'either upper resistor opened':'Divider drives low through 15k; healthy logic requests mute.',
        'either lower resistor shorted':'SENSE held low; healthy logic requests mute.',
        'one lower resistor opened or one upper resistor shorted':'May keep reporting healthy at 15.75 V. Electrical levels in divider_faults.',
        'READY output high impedance':'New 47.5k shunt signals loss. Original sensor-open plus intact pull-up stays high.',
        'one READY trace broken':'Receiver-side pulldown exists in both circuits. Capacitive delay depends on break location.',
        'READY actively driven high':'Neither clock nor pulldown detects a weak bias while the 2.5 V logic rail is still alive.',
        'READY actively driven low':'Permission blocked.',
        'receiver pulldown opened alone':'Functioning push-pull output still drives normally. A later output-open would be a second fault.',
        'common lower-divider connection lost or input pad detached':'No guaranteed indication. Losing both returns can expose the input to the whole gate rail; independent lower-resistor returns are required.'}
    native=MODULE.parent/'reverb-600/cad/08_control_supply.kicad_sch'
    assert 'U5' in native.read_text() and all(s not in native.read_text() for s in ('ISO7041','TPS3760','TLV4041'))
    result=dict(checkpoint='CB-484',hardware_verified=False,model=lib.name,model_sha256=MODEL_HASH,
        models_source='https://www.ti.com/lit/zip/SNVMC86', datasheet='https://www.ti.com/lit/ds/symlink/tlv4041.pdf',
        sources_sha256={**{k:digest(f) for k,f in files.items()},Path(__file__).name:digest(Path(__file__)),native.name:digest(native)},
        original=dict(falling_rail_threshold_V=mintrip,earliest_healthy_V=healthy,from_trip_to_floor_us=span,
          shunt_floor_A=(FLOOR-vcc)/feed-old_demand,lowest_gate_with_shunt_regulated_in_budget_V=old_hold_v,
          from_trip_to_last_guaranteed_shunt_current_us=old_end,clock_period_us=period,
          minimum_complete_periods_before_floor=int(span/max(period)),minimum_complete_periods_before_shunt_limit=int(old_end/max(period)),
          maximum_budget_threshold_to_valid_local_READY_us=deadline-central,
          local_2p5V_and_central_3p3V_valid=True,command_deadline_us=deadline),
        candidate=dict(code='TLV4041R1YKAR',top_ohm=TOP,bottom_parallel_ohm=[30000.,30000.],resistor_tolerance=.001,
           input_leakage_allowance_A=LEAK,comparator_and_bypass_allowance_A=10e-6,pulldown_ohm=PULL,pulldown_tolerance=.01,
           lowest_falling_V=min(falls),highest_falling_V=max(falls),lowest_rising_V=min(rises),highest_rising_V=max(rises),
           minimum_rearm_margin_V=healthy-max(rises),fastest_selected_trip_to_floor_us=elapsed(min(falls),FLOOR,cap,load,rr)*1e6,
           empty_2p5V_at_20V_island_A=empty,shunt_at_15p75V_A=shunt,
           unchanged_central_path_estimate_us=central,static_gate_logic_open_A=sink,
           r5_possible_ratio_low_limit=FLOOR/.4704, r5_possible_ratio_high_limit=healthy/.510),
        timing=timing,output_open=opens,divider_faults=guard,single_fault_meanings=fault_logic,
        held_low_gate_case=dict(gate_V=shelf,original_shunt_A=shelf_shunt,required_shunt_A=80e-6,
            trials=plateau,conclusion='While the assumed supply holds this voltage and the logic supplies remain valid, there is no loss-of-clock timeout. A stuck-high READY can grant permission indefinitely.'),
        limits='Slow loss following complete withdrawal of flyback charge, existing 3 mA plus 33k discharge, two selected effective capacitances. Clock is continuously powered. Direct READY crosses one isolator channel; downstream response is the previous nominal model with an allocated 31 ns AND delay. The TI model has fixed 355 ns delay and typical thresholds. Results are fixture candidates; no hot slow-ramp, converter ripple, latch/reset, common-mode or physical gate timing credit. No permission removal claim when READY is actively stuck high or the divider reports a false high.',
        physical_readings=None)
    print(json.dumps({k:result[k] for k in ('original','candidate')},indent=1))
    print('worst timing',max(r['estimated_to_permission_us'] for r in timing),'open',max(r['estimated_open_to_permission_us'] for r in opens))
    (OUT/'return-gate-brownout.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
