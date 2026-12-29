"""CB-486. Replay two separately wired gate-bias detectors and a clock veto."""
import argparse
from itertools import product
import json
from math import log
from pathlib import Path

import numpy as np
import check_return_gate_brownout as prev

OUT=prev.OUT
TOP=392e3
BOTTOM=121e3
READY_PULL=200e3
ENABLE_PULL=33.2e3
FEED=47.5e3
CLK_PULL=330e3
LEAK=25e-9
GATE_LOW=.600  # fixture target below the neighboring 2.3 V falling threshold minimum
GATE_DELAY=.0086  # us at 2.5 V +/-0.2, 15 pF, -40 to 85 C
FLOOR=15.75


def divider(extreme):
    return (TOP*(1+extreme*.001), BOTTOM*(1-extreme*.001), LEAK*extreme,
            (1.18+.012*extreme))


def raw_trip(extreme, rising=False):
    rt,rb,leak,ref=divider(extreme)
    return (1+4*rt/rb)*(ref+(.02 if rising else 0))+2*rt*leak


def trace(lib, original, fault, cap, ext_c, local, step):
    start=20e-6
    current=.003;preload=33000.;high=original['original']['earliest_healthy_V']
    val=divider(-1);trip=raw_trip(-1)
    rt,rb,leak,ref=val
    stop=start+prev.elapsed(high,15.7,cap,current,preload)+75e-6
    deck=['Two separate bias detectors, slow fall and held 15.7 V fault',
          f'.lib "{lib}"',f'Vlocal vcc 0 {local}',
          f'Brail gate 0 V=max(15.7,({high}+99)*exp(-max(time-{start},0)/{cap*preload})-99)']
    for role,res,out_pf in (('ready',READY_PULL,250),('enable',ENABLE_PULL,150)):
        faulty=fault.startswith(role+'_')
        # Separate physical resistors for each branch, including separately returned bottom legs.
        r1=.01 if faulty and fault.endswith('upper_short') else rt
        r3=1e15 if faulty and fault.endswith('lower_open') else rb
        deck.extend([f'R1{role} gate t{role} {r1}',f'R2{role} t{role} s{role} {rt}',
           f'R3{role} s{role} 0 {r3}',f'R4{role} s{role} 0 {rb}',
           f'I{role} s{role} 0 {leak-10e-12}',f'Cs{role} s{role} 0 {ext_c*1e-12}',
           # Shift only the input-equivalent reference to the published late
           # corner. The vendor propagation block stays nominal and unmodified.
           f'Vshift{role} i{role} s{role} {1.18-ref}',
           f'X{role} i{role} vcc 0 o{role} TLV4041R1',
           (f'Vhold{role} {role} 0 {local}' if faulty and fault.endswith('stuck_high') else f'Vlink{role} o{role} {role} 0'),
           f'RP{role} {role} 0 {res}',f'CL{role} {role} 0 {out_pf*1e-12}'])
    deck+=['.options reltol=0.0002','.end']
    net='\n'.join(deck)
    sp=prev.spice
    sp.load(net)
    try:
        sp.cmd('save v(gate) v(ready) v(enable)')
        sp.cmd(f'tran {step} {stop} 0 {step}')
        t,g,d,h=[np.asarray(sp.vector(k)) for k in ('time','v(gate)','v(ready)','v(enable)')]
        assert t[-1]>=stop-1e-12 and d[0]>.7*local and h[0]>2.29
        t0=prev.crossing(t,g,trip)
        assert abs(t0-start-prev.elapsed(high,trip,cap,current,preload))<1e-9
        row=dict(fault=fault,cap_F=cap,sense_pF=ext_c,local_V=local,max_step_us=step*1e6,
            net_sha256=prev.sha256(net.replace(str(lib),'TLV4041R1.lib').encode()).hexdigest())
        for role,w,limit in (('ready',d,.3*local),('enable',h,GATE_LOW)):
            row[role+'_us']=(prev.crossing(t,w,limit)-t0)*1e6 if w[-1]<limit else None
            row[role+'_at_floor_V']=float(np.interp(prev.crossing(t,g,FLOOR),t,w))
        return row
    finally:
        sp.cmd('destroy all');sp.cmd('remcirc')


def open_time(res,leak,c_pf,low,local):
    final=1.01*res*leak
    assert final<low
    return 1.01*res*c_pf*1e-12*log((local-final)/(low-final))*1e6


def main():
    pa=argparse.ArgumentParser(description=__doc__);pa.add_argument('tlv4041r1',type=Path);lib=pa.parse_args().tlv4041r1.resolve()
    assert prev.digest(lib)==prev.MODEL_HASH
    sources=[OUT/'return-gate-brownout.json',OUT/'return-series-echo.json']
    base,clock=[json.loads(p.read_text()) for p in sources]
    wired=base['candidate']['unchanged_central_path_estimate_us']
    command=clock['conditions']['command_deadline_us']
    # CB477 clock expiry already budgets four isolator hops. Add time for
    # both local gates, although the downstream island alone has fewer hops.
    driven_tail=wired-clock['conditions']['hop_allocation_us']
    tails=[r['series_expiry_upper_us']+driven_tail+2*GATE_DELAY for r in clock['additional_edge_bounds']]
    signals=[{'a':a,'b_tied_low':0,'c':c,'y':int(c and a)} for a,c in product((0,1),repeat=2)]
    faults=('none','ready_stuck_high','enable_stuck_high','ready_upper_short','ready_lower_open',
            'enable_upper_short','enable_lower_open')
    jobs=[(fault,cap,sense,local) for fault,cap,sense,local in product(faults,(2.2e-6,4.7e-6),(50,),(2.48,2.52))]
    jobs.extend([('none',2.2e-6,5,2.48),('none',4.7e-6,5,2.52)])
    rows=[]
    for job in jobs:
        coarse,fine=[trace(lib,base,*job,st) for st in (.12e-6,.06e-6)]
        delta=max(abs(fine[n]-coarse[n]) for n in ('ready_us','enable_us') if fine[n] is not None)
        assert delta<.15
        direct=None if fine['ready_us'] is None else fine['ready_us']+wired
        bounds=[None if fine['enable_us'] is None else fine['enable_us']+s for s in tails]
        both=[min(x for x in (direct,b) if x is not None) for b in bounds]
        assert max(both[:3])<command
        forbidden = None if job[0]=='none' else ('ready_us' if job[0].startswith('ready') else 'enable_us')
        assert forbidden is None or fine[forbidden] is None
        rows.append(dict(coarse=coarse,fine=fine,step_difference_us=delta,direct_permission_us=direct,
                         clock_permission_us=bounds,earliest_available_permission_us=both))
    # Independent event replay across source phase and both island positions.
    worst_enable=max(r['fine']['enable_us'] for r in rows if r['fine']['enable_us'] is not None)
    worst_ready=max(r['direct_permission_us'] for r in rows if r['direct_permission_us'] is not None)
    phase_cases=0;maxima=[0.]*4
    for island,period,width,phase,count in product(('A','B'),clock['conditions']['clock_period_us'],
          clock['conditions']['independent_timer_width_us'],np.linspace(0,1,101),range(4)):
        # In-flight source and extra rising edges land just before timer expiry.
        hops=(4 if island=='A' else 2)*clock['conditions']['hop_allocation_us']
        extra_gates=(2 if island=='A' else 1)*GATE_DELAY
        last=worst_enable-phase*period+hops+extra_gates
        for _ in range(count):last+=width-.001
        remove=last+width+driven_tail;maxima[count]=max(maxima[count],remove)
        assert remove<=worst_enable+tails[count]+1e-9
        phase_cases+=1
    # Normal DC, open comparator output and approved interface capacitance.
    v=2.52;rf=FEED*1.01
    parts=dict(isolator_A=48.3e-6,two_comparators_inc_bypass_A=20e-6,gate_A=1e-6,
        two_ISO_and_two_gate_pin_leakage_A=3e-6,
        two_15pF_loads_and_gate_internal_10pF_A=v*40e-12*50000.,
        four_pulldowns_A=sum(v/(.99*x) for x in (READY_PULL,ENABLE_PULL,CLK_PULL,CLK_PULL)))
    shunt=(FLOOR-v)/rf-sum(parts.values())
    div=(2*TOP+BOTTOM/2)*.999
    fault_div=(TOP+BOTTOM/2)*.999
    empty=20/(.99*FEED)+2*20/div+2*LEAK
    empty_fault=20/(.99*FEED)+20/div+20/fault_div+2*LEAK
    assert shunt>80e-6 and empty_fault<500e-6
    true_low=min(base['original']['earliest_healthy_V']-raw_trip(1,True),raw_trip(-1)-FLOOR)
    assert true_low>0
    opens=[dict(node='direct READY',cap_pF=250,logic_V=v0,
        after_open_us=open_time(READY_PULL,1e-6,250,.3*v0,v0)+wired) for v0 in (2.48,2.52)]
    opens.extend(dict(node='clock enable',cap_pF=c,logic_V=v,extra_edges=n,
        after_open_us=open_time(ENABLE_PULL,.5e-6,c,GATE_LOW,v)+tails[n]) for c,n in product((100,150,250),range(4)))
    assert all(r['after_open_us']<command for r in opens if r['node']=='direct READY' or (r['cap_pF']<=150 and r['extra_edges']<=2))
    r=dict(checkpoint='CB-486',hardware_verified=False,
       source_sha256={**{p.name:prev.digest(p) for p in sources+[Path(prev.__file__),Path(__file__)]},'TLV4041R1.lib':prev.MODEL_HASH},
       sources=['https://www.ti.com/lit/ds/symlink/sn74aup1g97.pdf','https://www.ti.com/lit/ds/symlink/tlv4041.pdf','https://www.ti.com/lit/zip/SNVMC86'],
       common_gate_boundary_V=raw_trip(-1),max_falling_V=raw_trip(1),max_rising_V=raw_trip(1,True),
       healthy_margin_V=base['original']['earliest_healthy_V']-raw_trip(1,True),
       min_time_from_common_boundary_to_floor_us=prev.elapsed(raw_trip(-1),FLOOR,2.2e-6,.003,33000)*1e6,
       spread_between_earliest_and_latest_corner_us=prev.elapsed(raw_trip(1),raw_trip(-1),2.2e-6,.003,33000)*1e6,
       original_TPS_latest_cross_after_new_boundary_us=prev.elapsed(raw_trip(-1),base['original']['falling_rail_threshold_V'],2.2e-6,.003,33000)*1e6,
       healthy_timing_slack_us=clock['conditions']['healthy_margin_us']-2*GATE_DELAY,
       local_comparator_delay_budget_with_two_extra_edges_us=command-tails[2],
       worst_ready_us=worst_ready,worst_enable_us=worst_enable,clock_veto_maxima_us=[worst_enable+s for s in tails],
       max_sense_step_difference_us=max(r['step_difference_us'] for r in rows),logic=signals,
       proposed=dict(top_series_each_ohm=[TOP,TOP],bottom_parallel_each_ohm=[BOTTOM,BOTTOM],tolerance=.001,
          leakage_budget_per_sense_A=LEAK,Rfeed_ohm=FEED,ready_pulldown_ohm=READY_PULL,
          enable_pulldown_ohm=ENABLE_PULL,clock_and_return_pulldowns_ohm=CLK_PULL,
          input_and_output_clock_C_pF=15.,max_enable_floating_C_pF=150.,max_ready_floating_C_pF=250.),
       local_supply=dict(playing_load_A=parts,minimum_shunt_at_floor_A=shunt,required_shunt_A=80e-6,
          empty_at_20V_A=empty,empty_with_one_top_short_at_20V_A=empty_fault,
          remaining_normal_shunt_A=shunt-80e-6,peak_normal_loaded_gate_input_at_20V_A=(20-2.48)/(.99*FEED)+40/div+2*LEAK),
       cases=rows,clock_phase_crosscheck=dict(cases=phase_cases,latest_us=maxima),open_outputs=opens,
       physical_readings=None,
       limits='Timing sum uses a typical comparator model with fixed 355 ns delay, shifted to the latest static threshold; mixed-voltage isolators use prior hop allocation; backed detector is a prior nominal simulation. A clock flowing through two independently qualified healthy gate-bias comparisons is required. No claim for common-mode failure or simultaneous defeat of both independent sensing paths.')
    (OUT/'return-dual-gate-sense.json').write_text(json.dumps(r,indent=1,allow_nan=False)+'\n')
    print(json.dumps({key:value for key,value in r.items() if key not in ('cases','open_outputs','sources','source_sha256')},indent=1))


if __name__=='__main__':
    main()
