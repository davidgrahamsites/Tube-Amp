"""Check the actual voltage, reference and two comparator outputs needed to restart."""
from hashlib import sha256
from itertools import product
import json

import numpy as np

from check_preamp_monitor_feed import HD, SIM, reset


# One physical source divider per node. Each monitor window has two comparators.
# Voltage in V; resistance in ohms. The last field is total installed bias allowed.
SENSE = {
    'MON': (3e6,1e6,.004,10e-9),
    'VR': (1e6,10e6,.02,10e-9),
    'CMP': (1.5e6,1e6,.004,5e-9),
    'HOLD': (1e6,10e6,.02,5e-9),
}
# Each threshold divider is fed only by CB-338's separate 2.5 V reference.
# Top resistor over 100k bottom, both within ±0.4 percent installed.
WINDOW = {
    'MON': (('minimum',29400.),('maximum',13700.)),
    'VR': (('minimum',13000.),('maximum',7500.)),
    'CMP': (('minimum',0.),),
    'HOLD': (('minimum',24900.),),
}
GUARD_REF_FRACTION = .002
DIFFERENTIAL_ERROR = .011  # offset, hysteresis and installed ground error combined


def corners(signal, ref_top):
    st, sb, btol, tap_i = SENSE[signal]
    values = []
    for signs in product((-1,1),repeat=8):
        a,b,c,d,e,f,g,h = signs
        top, bottom = st*(1+a*.004),sb*(1+b*btol)
        rt, rb = ref_top*(1+c*.004),100e3*(1+d*.004)
        reference = 2.5*(1+e*GUARD_REF_FRACTION)
        threshold = reference*rb/(rt+rb) + f*5e-9*rt*rb/(rt+rb)
        true = (threshold + g*DIFFERENTIAL_ERROR)*(1+top/bottom) + h*tap_i*top
        values.append(true)
    return [min(values),max(values)]


def passed(state, limits, strict):
    for node, criteria in limits.items():
        for direction, bounds in criteria.items():
            if direction=='minimum' and state[node] <= bounds[1 if strict else 0]:
                return False
            if direction=='maximum' and state[node] >= bounds[0 if strict else 1]:
                return False
    return True


def loaded_monitor_deck(raw, rfeed, primary_open=False, method='trap'):
    circuit, stop = reset.deck('trip')
    circuit = circuit.replace('VIN IN 0 320\n',f'VIN IN 0 {raw}\n')
    for ref, nodes in [('RFEED1','IN FEED1'),('RFEED2','FEED1 FEED2'),('RFEED3','FEED2 MON')]:
        source = f'{ref} {nodes} 22000\n'
        assert circuit.count(source)==1
        circuit = circuit.replace(source,f'{ref} {nodes} {rfeed:g}\n')
    if primary_open:
        old = 'BSH MON 0 I=max(0,(V(MON)-8.192)/1.5)'
        assert circuit.count(old)==1
        circuit = circuit.replace(old,'* 8.192 V shunt open')
    lines = [f'Rread{node} {node} TAP{node} {t:g}\nRreturn{node} TAP{node} 0 {b:g}'
             for node,(t,b,_,_) in SENSE.items()]
    lines.extend(['Bbackup MON 0 I=max(0,(V(MON)-10)/2)',
                  'Bbelowknee MON 0 I=5u*max(0,min(1,V(MON)/8))'])
    if method=='gear':
        lines.append('.options method=gear maxord=2')
    circuit = circuit.replace('\n.end\n','\n'+'\n'.join(lines)+'\n.end\n')
    return circuit, stop


def powered_wave(raw, rfeed, limits, step, primary_open=False, method='trap'):
    circuit, stop = loaded_monitor_deck(raw, rfeed, primary_open, method)
    sp = reset.sp
    sp.cmd('set ngbehavior=psa')
    sp.load(circuit)
    sp.cmd('save v(out) v(mon) v(vr) v(cmp) v(hold) i(vled)')
    sp.cmd(f'tran {step} {stop} 0 {step}')
    t = np.asarray(sp.vector('time'))
    row = dict(raw_V=raw,each_feed_ohm=rfeed,step_s=step,method=method,original_shunt_open=primary_open,
               completed_to_s=float(t[-1]) if len(t) else 0.,deck_sha256=sha256(circuit.encode()).hexdigest())
    if not len(t) or t[-1] < stop-1e-9:
        row['incomplete']=True
        row['messages']=[s.strip() for s in sp.logs[-45:] if 'timestep' in s.lower() or 'abort' in s.lower()][-3:]
        sp.cmd('destroy all')
        return row
    node = {key: np.asarray(sp.vector(f'v({key.lower()})')) for key in SENSE}
    out, led = (np.asarray(sp.vector(s)) for s in ('v(out)','i(vled)'))
    assert all(np.isfinite(x).all() for x in [t,out,led,*node.values()])
    # Guaranteed-high and possible-high envelopes; the latter is used for veto tests.
    certain,possible = (np.ones(len(t),dtype=bool) for _ in range(2))
    for key, criteria in limits.items():
        for direction,(lo,hi) in criteria.items():
            if direction=='minimum':
                certain &= node[key]>hi
                possible &= node[key]>lo
            else:
                certain &= node[key]<lo
                possible &= node[key]<hi
    lit = led >= .0005
    def transitions(mask):
        return [dict(time_s=float(t[k]),rail_V=float(out[k]),state=bool(mask[k]))
                for k in np.flatnonzero(mask[:-1]!=mask[1:])+1]
    # Allow settling at the switching edges. Inspect fixed windows on both sides.
    masks = [(t>.02)&(t<.09),(t>.21)&(t<.29),(t>.58)&(t<.64)]
    windows = [dict(certain_during=bool(certain[m].all()),possible_during=bool(possible[m].any()))
               for m in masks]
    if primary_open:
        assert not possible.any()
    else:
        assert windows[0]['certain_during'] and not windows[1]['possible_during'] and windows[2]['certain_during']
    row.update(node_ranges_V={k:[float(v.min()),float(v.max())] for k,v in node.items()},
               lamp_events=transitions(lit),certain_ready_events=transitions(certain),
               possible_ready_events=transitions(possible),low_trip_recovered_windows=windows)
    sp.cmd('destroy all')
    return row


def main():
    feed = json.loads((SIM/'preamp-monitor-feed.json').read_text())
    low = json.loads((SIM/'preamp-low-sense.json').read_text())
    previous = json.loads((SIM/'preamp-restart.json').read_text())
    original = json.loads((HD/'reset-contract.json').read_text())
    limits = {n:{k:corners(n,r) for k,r in criteria} for n,criteria in WINDOW.items()}
    original_monitor = json.loads((HD/'detector-contract.json').read_text())['monitor']['required_rail_range_V']
    assert limits['MON']['minimum'][0] >= original_monitor[0] and limits['MON']['maximum'][1] <= original_monitor[1]
    healthy_ref = [2.5*(1+e*original['reference_fraction']) for e in (-1,1)]
    cmp_min = (8./101000-.3e-6)/(1/101000+1/(3e6*.996)+1/(2.5e6*.996))
    hold_min = healthy_ref[0]-.005
    for mon,vr in product((8.,8.4),healthy_ref):
        assert passed(dict(MON=mon,VR=vr,CMP=cmp_min,HOLD=hold_min),limits,True)
    faults = []
    for key, values in dict(MON=(0.,6.,9.5,10.),VR=(0.,1.25,2.35,2.65),
                            CMP=(0.,.55,4.),HOLD=(0.,.55,1.5)).items():
        for value in values:
            state = dict(MON=8.2,VR=2.5,CMP=7.5,HOLD=2.49)
            state[key]=value
            permitted = passed(state,limits,False)
            assert not permitted,(key,value,limits)
            faults.append(dict(node=key,value_V=value,possible_ready=permitted))
    # Count the complete receiver load separately even where the old allowance included it.
    loads = {}
    for name,(t,b,f,i) in SENSE.items():
        maximum = 8.4 if name in ('MON','CMP') else 2.7
        loads[name] = maximum/(t*.996+b*(1-f))+i
    below_knee = 5e-6
    added = sum(loads.values())+below_knee
    spare = feed['surplus_over_required_at_300_A']-added
    feed_hi = 3*27000*1.05
    floor = 8.4+(feed['minimum_all_loads_A']+added)*feed_hi
    hold_change = loads['HOLD']*(original['isolation_ohm']+original['reset_ohm'])*1.004
    sense_gain = 1 + original['sense_upper_ohm']*1.004/(original['sense_lower_ohm']*.996)
    reset_floor = previous['minimum_reset_V']-hold_change*sense_gain
    # At the HD-012 reset crossing the hold transistor is actively low.
    # Only the reset/(isolation+reset) share of reference error reaches POS.
    r_iso_min = original['isolation_ohm']*(1-original['resistor_fraction'])
    r_reset_max = original['reset_ohm']*(1+original['resistor_fraction'])
    gain_to_reset = sense_gain*r_reset_max/(r_iso_min+r_reset_max)
    possible_floor = reset_floor-(healthy_ref[0]-limits['VR']['minimum'][0])*gain_to_reset
    spare_reset = reset_floor-low['four_second_rebound_ceiling_V']
    possible_margin = possible_floor-low['four_second_rebound_ceiling_V']
    assert spare>0 and floor<300 and spare_reset>2 and possible_margin>0
    cases = [(v,r,s,False) for v,r in ((300,28350),(320,28350),(550,25650)) for s in (20e-6,5e-6)]
    cases.append((550,25650,2.5e-6,False))
    cases.extend((v,r,20e-6,True) for v,r in ((300,28350),(550,25650)))
    waves = []
    for v,r,s,is_open in cases:
        wave = powered_wave(v,r,limits,s,is_open)
        waves.append(wave)
        if wave.get('incomplete'):
            waves.append(powered_wave(v,r,limits,s,is_open,'gear'))
    results = dict(checkpoint='CB-353',hardware_verified=False,comparator='TLV1854PWR',quantity=2,
                   proof_gate='SN74HC21N',control_power_supervisor='TPS3808G50DBVR',
                   control_reference='CB-338 REF3425',backup_shunt='LM4040CIM3-10.0/NOPB',
                   sense_network=SENSE,guard_divider_top_ohm=WINDOW,guard_divider_bottom_ohm=100000,
                   crossing_bounds_V=limits,healthy_min_CMP_V=cmp_min,healthy_min_HOLD_V=hold_min,
                   added_node_loads_A=loads,backup_shunt_off_allocation_A=below_knee,
                   full_added_draw_A=added,minimum_feed_surplus_at_300_A=spare,
                   minimum_raw_for_full_current_allocation_V=floor,
                   backup_max_current_A=550/feed['minimum_intact_string_ohm'],
                   backup_shunt_allocated_max_V=10.3,loaded_reset_floor_V=reset_floor,
                   margin_over_four_second_rebound_V=spare_reset,faintest_permitted_reference_V=limits['VR']['minimum'][0],
                   reset_floor_over_full_ready_window_V=possible_floor,
                   margin_over_rebound_full_window_V=possible_margin,faults=faults,powered_waves=waves,
                   input_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                       [SIM/'preamp-monitor-feed.json',SIM/'preamp-low-sense.json',SIM/'preamp-restart.json',
                        HD/'reset-contract.json',HD/'detector-contract.json',HD/'sources/LM2903B.lib']},
                   sources=['https://www.ti.com/lit/ds/symlink/tlv1854.pdf',
                            'https://www.ti.com/lit/ds/symlink/sn74hc21.pdf',
                            'https://www.ti.com/lit/ds/symlink/tps3808.pdf',
                            'https://www.ti.com/lit/ds/symlink/lm4040-n.pdf',
                            'https://www.ti.com/lit/ds/symlink/ref34.pdf'],
                   scope='Six comparator inequalities with independent tolerance endpoints. The powered TI LM2903B fixture has the actual resistive loads. Both shunts and the 2.5 V source are behavioral, and the TLV1854 is evaluated by an input error envelope. Startup at low VCC, hot off-state shunt draw, transient edge capture, socket behavior and the real guard reference require hardware checks.')
    (SIM/'preamp-monitor-ready.json').write_text(json.dumps(results,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
